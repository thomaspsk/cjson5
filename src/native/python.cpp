#define PY_SSIZE_T_CLEAN
#include <Python.h>
#include "parser.hpp"
#include <memory>
#include <new>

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
PyMethodDef methods[] = {
    {"decode", decode, METH_VARARGS, "Private native decode boundary."},
    {nullptr, nullptr, 0, nullptr}
};
PyModuleDef module = {
    PyModuleDef_HEAD_INIT, "_core", "cjson5 native decoder", 0, methods,
    nullptr, nullptr, nullptr, nullptr
};
}  // namespace
PyMODINIT_FUNC PyInit__core() { return PyModule_Create(&module); }
