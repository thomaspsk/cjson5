#define PY_SSIZE_T_CLEAN
#include <Python.h>

#include "parser.hpp"
#include <memory>
#include <new>

namespace {
struct Decref { void operator()(PyObject* value) const { Py_XDECREF(value); } };
using Owned = std::unique_ptr<PyObject, Decref>;

PyObject* convert(const std::vector<cjson5::Node>& nodes) {
    std::vector<Owned> values(nodes.size());
    // Children follow parents in the arena; reverse traversal is bottom-up.
    for (std::size_t i = nodes.size(); i-- > 0;) {
        const auto& node = nodes[i];
        const bool object = node.kind == cjson5::Kind::object;
        values[i].reset(object ? PyDict_New() : PyList_New(0));
        if (!values[i]) return nullptr;
        for (std::size_t j = 0; j < node.children.size(); ++j) {
            PyObject* child = values[node.children[j]].get();  // borrowed
            if (object) {
                const auto& text = node.keys[j];
                Owned key(PyUnicode_FromKindAndData(
                    PyUnicode_4BYTE_KIND, text.data(), static_cast<Py_ssize_t>(text.size())));
                if (!key || PyDict_SetItem(values[i].get(), key.get(), child) < 0)
                    return nullptr;
            } else if (PyList_Append(values[i].get(), child) < 0) {
                return nullptr;
            }
        }
    }
    return values[0].release();
}

PyObject* loads(PyObject*, PyObject* args, PyObject* kwargs) {
    PyObject* input;
    static const char* names[] = {"s", nullptr};
    if (!PyArg_ParseTupleAndKeywords(args, kwargs, "U:loads",
                                    const_cast<char**>(names), &input)) return nullptr;
    try {
        std::u32string source;
        const auto length = PyUnicode_GetLength(input);
        if (length < 0) return nullptr;
        source.reserve(static_cast<std::size_t>(length));
        for (Py_ssize_t i = 0; i < length; ++i) {
            const auto c = PyUnicode_ReadChar(input, i);
            if (c == static_cast<Py_UCS4>(-1) && PyErr_Occurred()) return nullptr;
            source.push_back(static_cast<char32_t>(c));
        }
        return convert(cjson5::parse(source));
    } catch (const cjson5::Unsupported& error) {
        PyErr_Format(PyExc_NotImplementedError, "%s at character %zu", error.what(), error.pos);
    } catch (const cjson5::DepthError& error) {
        PyErr_Format(PyExc_RecursionError, "%s at character %zu", error.what(), error.pos);
    } catch (const cjson5::ParseError& error) {
        PyErr_Format(PyExc_ValueError, "%s at character %zu", error.what(), error.pos);
    } catch (const std::bad_alloc&) {
        PyErr_NoMemory();
    } catch (const std::exception& error) {
        PyErr_SetString(PyExc_RuntimeError, error.what());
    } catch (...) {
        PyErr_SetString(PyExc_RuntimeError, "Unexpected native exception");
    }
    return nullptr;
}

PyObject* dumps(PyObject*, PyObject* args, PyObject* kwargs) {
    PyObject* input;
    static const char* names[] = {"obj", nullptr};
    if (!PyArg_ParseTupleAndKeywords(args, kwargs, "O:dumps",
                                    const_cast<char**>(names), &input)) return nullptr;
    PyErr_SetString(PyExc_NotImplementedError, "Encoding is not implemented yet (M2)");
    return nullptr;
}

PyMethodDef methods[] = {
    // CPython dispatches these through the keyword-call ABI selected by flags.
    // Cast through a generic function pointer as CPython's method helpers do.
    {"loads", reinterpret_cast<PyCFunction>(reinterpret_cast<void(*)(void)>(loads)),
     METH_VARARGS | METH_KEYWORDS,
     "Decode the M0 container subset; full JSON5 decoding is planned for M1."},
    {"dumps", reinterpret_cast<PyCFunction>(reinterpret_cast<void(*)(void)>(dumps)),
     METH_VARARGS | METH_KEYWORDS,
     "Reserved encoder entry point (M2)."},
    {nullptr, nullptr, 0, nullptr}
};
PyModuleDef module = {
    PyModuleDef_HEAD_INIT, "_core", "cjson5 native development core", 0, methods,
    nullptr, nullptr, nullptr, nullptr
};
}  // namespace

PyMODINIT_FUNC PyInit__core() { return PyModule_Create(&module); }
