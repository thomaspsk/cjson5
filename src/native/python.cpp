#define PY_SSIZE_T_CLEAN
#include <Python.h>
#include "parser.hpp"
#include "encoder.hpp"
#include <memory>
#include <new>

PyObject* cjson5_job(PyObject*, PyObject*);

namespace {
struct Decref { void operator()(PyObject* value) const { Py_XDECREF(value); } };
using Owned = std::unique_ptr<PyObject, Decref>;
struct Detached {
    PyThreadState* state = PyEval_SaveThread();
    ~Detached() { PyEval_RestoreThread(state); }
};
Owned unicode(const std::u32string& text) {
    return Owned(PyUnicode_FromKindAndData(
        PyUnicode_4BYTE_KIND, text.data(), static_cast<Py_ssize_t>(text.size())));
}
Owned callback(PyObject* policy, const char* kind, PyObject* payload, std::size_t pos) {
    return Owned(PyObject_CallFunction(policy, "sOn", kind, payload,
                                      static_cast<Py_ssize_t>(pos)));
}
PyObject* convert(const cjson5::Document& doc, PyObject* policy) {
    if (doc.raw_separator != std::u32string::npos) {
        auto warned = callback(policy, "warning", Py_None, doc.raw_separator);
        if (!warned) return nullptr;
    }
    std::vector<Owned> values(doc.nodes.size());
    for (const auto i : doc.completed) {
        const auto& node = doc.nodes[i];
        using cjson5::Kind;
        if (node.kind == Kind::array || node.kind == Kind::object) {
            Owned items(PyList_New(static_cast<Py_ssize_t>(node.children.size())));
            if (!items) return nullptr;
            for (std::size_t j = 0; j < node.children.size(); ++j) {
                auto& child = values[node.children[j]];
                if (node.kind == Kind::object) {
                    auto key = unicode(node.keys[j]);
                    if (!key) return nullptr;
                    Owned triple(Py_BuildValue("OOn", key.get(), child.get(),
                        static_cast<Py_ssize_t>(node.key_positions[j])));
                    if (!triple) return nullptr;
                    PyList_SET_ITEM(items.get(), static_cast<Py_ssize_t>(j), triple.release());
                    child.reset();
                } else {
                    PyList_SET_ITEM(items.get(), static_cast<Py_ssize_t>(j), child.release());
                }
            }
            values[i] = node.kind == Kind::object
                ? callback(policy, "object", items.get(), node.pos) : std::move(items);
        } else if (node.kind == Kind::null) values[i].reset(Py_NewRef(Py_None));
        else if (node.kind == Kind::boolean)
            values[i].reset(PyBool_FromLong(node.text == U"true"));
        else {
            auto text = unicode(node.text);
            if (!text) return nullptr;
            if (node.kind == Kind::string) values[i] = std::move(text);
            else values[i] = callback(policy, node.kind == Kind::integer ? "integer" :
                node.kind == Kind::floating ? "float" : "constant", text.get(), node.pos);
        }
        if (!values[i]) return nullptr;
    }
    return values[0].release();
}

// Private facade boundary: owned Unicode, bounded depth and per-call policy/types.
PyObject* decode(PyObject*, PyObject* args) {
    PyObject *input, *policy, *decode_error, *limit_error;
    Py_ssize_t depth;
    if (!PyArg_ParseTuple(args, "UnOOO:decode", &input, &depth, &policy,
                          &decode_error, &limit_error)) return nullptr;
    if (depth < 0 || !PyCallable_Check(policy) || !PyExceptionClass_Check(decode_error) ||
        !PyExceptionClass_Check(limit_error)) {
        PyErr_SetString(PyExc_TypeError, "Invalid internal decode arguments");
        return nullptr;
    }
    try {
        std::u32string source;
        const auto length = PyUnicode_GetLength(input);
        if (length < 0) return nullptr;
        source.reserve(static_cast<std::size_t>(length));
        // Input has been decoded/snapshotted. Never borrow writable buffers.
        const auto kind = PyUnicode_KIND(input);
        const auto data = PyUnicode_DATA(input);
        for (Py_ssize_t i = 0; i < length; ++i)
            source.push_back(static_cast<char32_t>(PyUnicode_READ(kind, data, i)));
        cjson5::Document doc;
        {
            Detached detached;
            doc = cjson5::parse(source, static_cast<std::size_t>(depth));
        }
        return convert(doc, policy);
    } catch (const cjson5::DepthError& error) {
        Owned instance(PyObject_CallFunction(limit_error, "snnOn", "max_depth", depth,
            static_cast<Py_ssize_t>(error.observed), input, static_cast<Py_ssize_t>(error.pos)));
        if (instance) PyErr_SetObject(limit_error, instance.get());
    } catch (const cjson5::ParseError& error) {
        Owned instance(PyObject_CallFunction(decode_error, "sOn", error.what(), input,
                                             static_cast<Py_ssize_t>(error.pos)));
        if (instance) PyErr_SetObject(decode_error, instance.get());
    } catch (const std::bad_alloc&) {
        PyErr_NoMemory();
    } catch (const std::exception& error) {
        PyErr_SetString(PyExc_RuntimeError, error.what());
    } catch (...) {
        PyErr_SetString(PyExc_RuntimeError, "Unexpected native exception");
    }
    return nullptr;
}
// Copy every Python payload before detaching. No borrowed graph reaches render.
bool copy_unicode(PyObject* value, std::u32string& out) {
    if (!PyUnicode_Check(value)) {
        PyErr_SetString(PyExc_TypeError, "Snapshot text must be str");
        return false;
    }
    const auto length = PyUnicode_GetLength(value);
    if (length < 0) return false;
    out.reserve(static_cast<std::size_t>(length));
    const auto kind = PyUnicode_KIND(value);
    const auto data = PyUnicode_DATA(value);
    for (Py_ssize_t i = 0; i < length; ++i)
        out.push_back(static_cast<char32_t>(PyUnicode_READ(kind, data, i)));
    return true;
}
PyObject* encode(PyObject*, PyObject* args) {
    PyObject *snapshot, *ascii, *quote_keys, *single, *trailing, *indent;
    PyObject *item_sep, *key_sep, *limit_error;
    Py_ssize_t cap;
    if (!PyArg_ParseTuple(args, "OOOOOOOOnO:encode", &snapshot, &ascii, &quote_keys,
                          &single, &trailing, &indent, &item_sep, &key_sep, &cap,
                          &limit_error)) return nullptr;
    if (!PyList_CheckExact(snapshot) || !PyBool_Check(ascii) || !PyBool_Check(quote_keys) ||
        !PyBool_Check(single) || !PyBool_Check(trailing) || cap < 0 ||
        !PyExceptionClass_Check(limit_error)) {
        PyErr_SetString(PyExc_TypeError, "Invalid internal encode arguments");
        return nullptr;
    }
    try {
        cjson5::EncodeOptions opts;
        opts.ensure_ascii = ascii == Py_True;
        opts.quote_keys = quote_keys == Py_True;
        opts.single_quotes = single == Py_True;
        opts.trailing_commas = trailing == Py_True;
        opts.pretty = indent != Py_None;
        opts.max_size = static_cast<std::size_t>(cap);
        if (PyLong_CheckExact(indent)) {
            const auto count = PyLong_AsSize_t(indent);
            if (PyErr_Occurred()) return nullptr;
            opts.indent_spaces = count;
        } else if (indent != Py_None && !copy_unicode(indent, opts.indent)) return nullptr;
        opts.item_separator.clear();
        opts.key_separator.clear();
        if (!copy_unicode(item_sep, opts.item_separator) ||
            !copy_unicode(key_sep, opts.key_separator)) return nullptr;
        cjson5::Document doc;
        const auto count = PyList_GET_SIZE(snapshot);
        doc.nodes.reserve(static_cast<std::size_t>(count));
        for (Py_ssize_t i = 0; i < count; ++i) {
            PyObject *tag, *text, *children, *keys;
            if (!PyTuple_CheckExact(PyList_GET_ITEM(snapshot, i))) {
                PyErr_SetString(PyExc_TypeError, "Snapshot nodes must be tuples"); return nullptr;
            }
            if (!PyArg_ParseTuple(PyList_GET_ITEM(snapshot, i), "UOO!O!:snapshot", &tag,
                                  &text, &PyList_Type, &children, &PyList_Type, &keys))
                return nullptr;
            if (PyUnicode_GetLength(tag) != 1) {
                PyErr_SetString(PyExc_ValueError, "Invalid snapshot kind"); return nullptr;
            }
            const auto letter = PyUnicode_ReadChar(tag, 0);
            cjson5::Kind kind;
            if (letter == 'o') kind = cjson5::Kind::object;
            else if (letter == 'a') kind = cjson5::Kind::array;
            else if (letter == 's') kind = cjson5::Kind::string;
            else if (letter == 'n') kind = cjson5::Kind::integer;
            else { PyErr_SetString(PyExc_ValueError, "Invalid snapshot kind"); return nullptr; }
            cjson5::Node node{kind, 0, {}, {}, {}, {}};
            if (!copy_unicode(text, node.text)) return nullptr;
            for (Py_ssize_t j = 0; j < PyList_GET_SIZE(children); ++j) {
                if (!PyLong_CheckExact(PyList_GET_ITEM(children, j))) {
                    PyErr_SetString(PyExc_TypeError, "Snapshot indices must be integers"); return nullptr;
                }
                const auto child = PyLong_AsSize_t(PyList_GET_ITEM(children, j));
                if (PyErr_Occurred()) return nullptr;
                node.children.push_back(child);
            }
            for (Py_ssize_t j = 0; j < PyList_GET_SIZE(keys); ++j) {
                std::u32string key;
                if (!copy_unicode(PyList_GET_ITEM(keys, j), key)) return nullptr;
                node.keys.push_back(std::move(key));
            }
            doc.nodes.push_back(std::move(node));
        }
        std::u32string output;
        {
            Detached detached;
            output = cjson5::render(doc, opts);
        }
        return unicode(output).release();
    } catch (const cjson5::OutputSizeError& error) {
        Owned limit(PyLong_FromSize_t(error.limit));
        Owned observed(PyLong_FromSize_t(error.limit + 1));
        if (!limit || !observed) return nullptr;
        Owned instance(PyObject_CallFunction(limit_error, "sOO", "max_size", limit.get(), observed.get()));
        if (instance) PyErr_SetObject(limit_error, instance.get());
    } catch (const std::bad_alloc&) {
        PyErr_NoMemory();
    } catch (const std::invalid_argument& error) {
        PyErr_SetString(PyExc_ValueError, error.what());
    } catch (const cjson5::ParseError& error) {
        PyErr_SetString(PyExc_ValueError, error.what());
    } catch (const std::exception& error) {
        PyErr_SetString(PyExc_RuntimeError, error.what());
    } catch (...) {
        PyErr_SetString(PyExc_RuntimeError, "Unexpected native exception");
    }
    return nullptr;
}
PyMethodDef methods[] = {
    {"job", cjson5_job, METH_VARARGS, "Private cancellable native arena operations."},
    {"decode", decode, METH_VARARGS, "Private native decode boundary."},
    {"encode", encode, METH_VARARGS, "Private owned-snapshot render boundary."},
    {nullptr, nullptr, 0, nullptr}
};
PyModuleDef module = {
    PyModuleDef_HEAD_INIT, "_core", "cjson5 native conversion", 0, methods,
    nullptr, nullptr, nullptr, nullptr
};
}  // namespace
PyMODINIT_FUNC PyInit__core() { return PyModule_Create(&module); }
