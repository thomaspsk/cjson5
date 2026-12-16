#define PY_SSIZE_T_CLEAN
#include <Python.h>
#include "parser.hpp"
#include "encoder.hpp"
#include <cmath>
#include <memory>
#include <unordered_set>
#include <new>
#include <utility>

PyObject* cjson5_job(PyObject*, PyObject*);

namespace {
struct Decref { void operator()(PyObject* value) const { Py_XDECREF(value); } };
using Owned = std::unique_ptr<PyObject, Decref>;
struct Detached {
    PyThreadState* state = PyEval_SaveThread();
    ~Detached() { PyEval_RestoreThread(state); }
};
Owned unicode(cjson5::TextView text) {
    return Owned(PyUnicode_FromKindAndData(
        PyUnicode_4BYTE_KIND, text.data, static_cast<Py_ssize_t>(text.size)));
}
Owned callback(PyObject* policy, const char* kind, PyObject* payload, std::size_t pos) {
    return Owned(PyObject_CallFunction(policy, "sOn", kind, payload,
                                      static_cast<Py_ssize_t>(pos)));
}
PyObject* convert(const cjson5::ParsedDocument& doc, PyObject* policy, bool direct) {
    if (doc.raw_separator != std::u32string::npos) {
        auto warned = callback(policy, "warning", Py_None, doc.raw_separator);
        if (!warned) return nullptr;
    }
    // The last N completed values are the next container's direct children.
    // Node addresses remain stable because parsing has finished.
    struct Value { Owned object; const cjson5::ParsedNode* node; };
    std::vector<Value> values;
    for (const auto& node : doc.nodes) {
        using cjson5::Kind;
        Owned result;
        if (node.container()) {
            if (node.size > values.size()) throw std::logic_error("Missing child values");
            const auto first = values.size() - node.size;
            const bool dict = direct && node.kind == Kind::object;
            result.reset(dict ? PyDict_New() : PyList_New(static_cast<Py_ssize_t>(node.size)));
            if (!result) return nullptr;
            for (std::size_t j = 0; j < node.size; ++j) {
                auto& child = values[first + j];
                if (node.kind == Kind::array) {
                    PyList_SET_ITEM(result.get(), static_cast<Py_ssize_t>(j), child.object.release());
                    continue;
                }
                auto key = unicode(doc.key(*child.node));
                if (!key) return nullptr;
                if (dict) {
                    if (PyDict_SetItem(result.get(), key.get(), child.object.get()) < 0)
                        return nullptr;
                } else {
                    Owned triple(Py_BuildValue("OOn", key.get(), child.object.get(),
                        static_cast<Py_ssize_t>(child.node->key.pos)));
                    if (!triple) return nullptr;
                    PyList_SET_ITEM(result.get(), static_cast<Py_ssize_t>(j), triple.release());
                }
            }
            values.resize(first);
            if (node.kind == Kind::object && !dict)
                result = callback(policy, "object", result.get(), node.pos);
        } else if (node.kind == Kind::null) result.reset(Py_NewRef(Py_None));
        else if (node.kind == Kind::boolean)
            result.reset(PyBool_FromLong(doc.source.at(node.pos) == U't'));
        else {
            auto text = unicode(doc.text(node));
            if (!text) return nullptr;
            if (node.kind == Kind::string) result = std::move(text);
            else if (direct && node.kind == Kind::floating)
                result.reset(PyFloat_FromString(text.get()));
            // Stay well below CPython's minimum configurable decimal cap (640).
            // Longer tokens use the policy for positioned limit errors. After
            // JSON5 validation, base 0 accepts exactly our decimal and hex forms.
            else if (direct && node.kind == Kind::integer && node.size <= 64)
                result.reset(PyLong_FromUnicodeObject(text.get(), 0));
            else result = callback(policy, node.kind == Kind::integer ? "integer" :
                node.kind == Kind::floating ? "float" : "constant", text.get(), node.pos);
        }
        if (!result) return nullptr;
        values.push_back({std::move(result), &node});
    }
    if (values.size() != 1) throw std::logic_error("Invalid parsed document");
    return values.back().object.release();
}

// Private facade boundary: owned Unicode, bounded depth and per-call policy/types.
PyObject* decode(PyObject*, PyObject* args) {
    PyObject *input, *policy, *decode_error, *limit_error, *direct = Py_False;
    Py_ssize_t depth;
    if (!PyArg_ParseTuple(args, "UnOOO|O!:decode", &input, &depth, &policy,
                          &decode_error, &limit_error, &PyBool_Type, &direct)) return nullptr;
    if (depth < 0 || !PyCallable_Check(policy) || !PyExceptionClass_Check(decode_error) ||
        !PyExceptionClass_Check(limit_error)) {
        PyErr_SetString(PyExc_TypeError, "Invalid internal decode arguments");
        return nullptr;
    }
    try {
        std::u32string source;
        const auto length = PyUnicode_GetLength(input);
        if (length < 0) return nullptr;
        // Widen the entire range once, before detaching from Python.
        const auto copy = [&](const auto* data) { source.assign(data, data + length); };
        switch (PyUnicode_KIND(input)) {
            case PyUnicode_1BYTE_KIND: copy(PyUnicode_1BYTE_DATA(input)); break;
            case PyUnicode_2BYTE_KIND: copy(PyUnicode_2BYTE_DATA(input)); break;
            case PyUnicode_4BYTE_KIND: copy(PyUnicode_4BYTE_DATA(input)); break;
            default: throw std::logic_error("Invalid Unicode storage kind");
        }
        cjson5::ParsedDocument doc;
        {
            Detached detached;
            doc = cjson5::parse(std::move(source), static_cast<std::size_t>(depth));
        }
        return convert(doc, policy, direct == Py_True);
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
// Traverse exact builtins only. The arguments keep the root alive, and this
// walk holds the GIL without calling user code. A miss discards the partial
// document and lets the facade apply its full conversion and error policies.
bool copy_builtins(PyObject* value, std::size_t max_depth, cjson5::Document& doc) {
    using cjson5::Kind;
    struct Frame {
        PyObject* container;
        std::size_t index;
        Py_ssize_t cursor;
    };
    std::vector<Frame> stack;
    std::unordered_set<PyObject*> active;
    while (true) {
        const auto index = doc.nodes.size();
        if (!stack.empty()) doc.nodes[stack.back().index].children.push_back(index);
        if (PyDict_CheckExact(value) || PyList_CheckExact(value) || PyTuple_CheckExact(value)) {
            if (stack.size() >= max_depth) return false;
            // Only active ancestors are cycles. Shared siblings expand separately.
            if (!active.insert(value).second) return false;
            const bool object = PyDict_CheckExact(value);
            const auto count = static_cast<std::size_t>(object ? PyDict_GET_SIZE(value) :
                PyList_CheckExact(value) ? PyList_GET_SIZE(value) : PyTuple_GET_SIZE(value));
            if (index == 0) doc.nodes.reserve(count + 1);
            doc.nodes.push_back({object ? Kind::object : Kind::array, {}, {}, {}});
            doc.nodes.back().children.reserve(count);
            if (object) doc.nodes.back().keys.reserve(count);
            stack.push_back({value, index, 0});
        } else {
            doc.nodes.push_back({Kind::integer, {}, {}, {}});
            auto& node = doc.nodes.back();
            if (PyUnicode_CheckExact(value)) {
                node.kind = Kind::string;
                if (!copy_unicode(value, node.text)) return false;
            } else if (value == Py_None) {
                node.kind = Kind::null;
            } else if (PyBool_Check(value)) {
                node.kind = Kind::boolean;
                node.text = value == Py_True ? U"true" : U"false";
            } else {
                if (PyLong_CheckExact(value)) {
                    // Larger integers need the facade's interpreter digit-limit policy.
                    int overflow = 0;
                    PyLong_AsLongLongAndOverflow(value, &overflow);
                    if (overflow || PyErr_Occurred()) return false;
                } else if (PyFloat_CheckExact(value)) {
                    if (!std::isfinite(PyFloat_AS_DOUBLE(value))) return false;
                    node.kind = Kind::floating;
                } else return false;
                Owned text(PyObject_Repr(value));
                if (!text || !copy_unicode(text.get(), node.text)) return false;
            }
        }
        // Use indices across node-vector growth. Dict cursors are opaque and
        // must only be advanced by PyDict_Next.
        while (!stack.empty()) {
            auto& frame = stack.back();
            auto* container = frame.container;
            if (PyDict_CheckExact(container)) {
                PyObject* key;
                if (PyDict_Next(container, &frame.cursor, &key, &value)) {
                    if (!PyUnicode_CheckExact(key)) return false;
                    auto& keys = doc.nodes[frame.index].keys;
                    keys.emplace_back();
                    if (!copy_unicode(key, keys.back())) return false;
                    break;
                }
            } else if (PyList_CheckExact(container)) {
                if (frame.cursor < PyList_GET_SIZE(container)) {
                    value = PyList_GET_ITEM(container, frame.cursor);
                    ++frame.cursor;
                    break;
                }
            } else if (frame.cursor < PyTuple_GET_SIZE(container)) {
                value = PyTuple_GET_ITEM(container, frame.cursor);
                ++frame.cursor;
                break;
            }
            active.erase(container);
            stack.pop_back();
        }
        if (stack.empty()) return true;
    }
}

bool copy_snapshot(PyObject* snapshot, cjson5::Document& doc) {
    const auto count = PyList_GET_SIZE(snapshot);
    doc.nodes.reserve(static_cast<std::size_t>(count));
    for (Py_ssize_t i = 0; i < count; ++i) {
        PyObject *tag, *text, *children, *keys;
        if (!PyTuple_CheckExact(PyList_GET_ITEM(snapshot, i))) {
            PyErr_SetString(PyExc_TypeError, "Snapshot nodes must be tuples"); return false;
        }
        if (!PyArg_ParseTuple(PyList_GET_ITEM(snapshot, i), "UOO!O!:snapshot", &tag,
                              &text, &PyList_Type, &children, &PyList_Type, &keys))
            return false;
        if (PyUnicode_GetLength(tag) != 1) {
            PyErr_SetString(PyExc_ValueError, "Invalid snapshot kind"); return false;
        }
        const auto letter = PyUnicode_ReadChar(tag, 0);
        cjson5::Kind kind;
        if (letter == 'o') kind = cjson5::Kind::object;
        else if (letter == 'a') kind = cjson5::Kind::array;
        else if (letter == 's') kind = cjson5::Kind::string;
        else if (letter == 'n') kind = cjson5::Kind::integer;
        else { PyErr_SetString(PyExc_ValueError, "Invalid snapshot kind"); return false; }
        cjson5::Node node{kind, {}, {}, {}};
        if (!copy_unicode(text, node.text)) return false;
        for (Py_ssize_t j = 0; j < PyList_GET_SIZE(children); ++j) {
            if (!PyLong_CheckExact(PyList_GET_ITEM(children, j))) {
                PyErr_SetString(PyExc_TypeError, "Snapshot indices must be integers"); return false;
            }
            const auto child = PyLong_AsSize_t(PyList_GET_ITEM(children, j));
            if (PyErr_Occurred()) return false;
            node.children.push_back(child);
        }
        for (Py_ssize_t j = 0; j < PyList_GET_SIZE(keys); ++j) {
            std::u32string key;
            if (!copy_unicode(PyList_GET_ITEM(keys, j), key)) return false;
            node.keys.push_back(std::move(key));
        }
        doc.nodes.push_back(std::move(node));
    }
    return true;
}

PyObject* encode_impl(PyObject* args, bool direct) {
    PyObject *snapshot, *ascii, *quote_keys, *single, *trailing, *indent;
    PyObject *item_sep, *key_sep, *limit_error;
    Py_ssize_t cap = PY_SSIZE_T_MAX, depth = 0;
    if (direct) {
        if (!PyArg_ParseTuple(args, "OnOOOOOOOnO:try_encode", &snapshot, &depth, &ascii,
                              &quote_keys, &single, &trailing, &indent, &item_sep, &key_sep,
                              &cap, &limit_error))
            return nullptr;
    } else if (!PyArg_ParseTuple(args, "OOOOOOOOnO:encode", &snapshot, &ascii, &quote_keys,
                          &single, &trailing, &indent, &item_sep, &key_sep, &cap,
                          &limit_error)) return nullptr;
    if ((!direct && !PyList_CheckExact(snapshot)) || depth < 0 ||
        !PyBool_Check(ascii) || !PyBool_Check(quote_keys) ||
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
        if (direct) {
            if (!copy_builtins(snapshot, static_cast<std::size_t>(depth), doc)) {
                if (PyErr_Occurred()) return nullptr;
                Py_RETURN_NONE;
            }
        } else if (!copy_snapshot(snapshot, doc)) return nullptr;
        std::u32string output;
        {
            Detached detached;
            output = cjson5::render(doc, opts);
        }
        return unicode({output.data(), output.size()}).release();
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
PyObject* encode(PyObject*, PyObject* args) { return encode_impl(args, false); }
PyObject* try_encode(PyObject*, PyObject* args) { return encode_impl(args, true); }

PyMethodDef methods[] = {
    {"try_encode", try_encode, METH_VARARGS, "Encode exact builtins, or return None for facade conversion."},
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
