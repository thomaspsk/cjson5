#define PY_SSIZE_T_CLEAN
#include <Python.h>
#include "encoder.hpp"
#include <algorithm>
#include <memory>

namespace {
struct Detached {
    PyThreadState* state = PyEval_SaveThread();
    ~Detached() { PyEval_RestoreThread(state); }
};
struct Job {
    std::atomic<bool> cancelled{false}, busy{false};
    std::u32string source, output;
    cjson5::Document doc;
};
constexpr const char* capsule_name = "cjson5.async_job";
void destroy(PyObject* capsule) {
    auto* job = static_cast<Job*>(PyCapsule_GetPointer(capsule, capsule_name));
    if (job) { Detached detached; delete job; }
}
struct Lock {
    Job& job;
    explicit Lock(Job& value) : job(value) {
        if (job.busy.exchange(true)) throw std::invalid_argument("Native job is busy");
    }
    ~Lock() { job.busy.store(false); }
};
bool copy(PyObject* value, std::u32string& text, bool bounded = true) {
    if (!PyUnicode_Check(value)) {
        PyErr_SetString(PyExc_TypeError, "Expected str"); return false;
    }
    // As in the synchronous binding, prepare legacy strings on CPython 3.11
    // and propagate conversion failures before accessing the raw data.
    const auto size = PyUnicode_GetLength(value);
    if (size < 0) return false;
    if (bounded && size > 65536) {
        PyErr_SetString(PyExc_ValueError, "Transfer exceeds 65536 characters"); return false;
    }
    const auto kind = PyUnicode_KIND(value);
    const auto data = PyUnicode_DATA(value);
    for (Py_ssize_t i = 0; i < size; ++i)
        text.push_back(static_cast<char32_t>(PyUnicode_READ(kind, data, i)));
    return true;
}
PyObject* slice(const std::u32string& text, std::size_t start) {
    if (start > text.size()) throw std::out_of_range("Invalid text offset");
    const auto count = std::min<std::size_t>(65536, text.size() - start);
    return PyUnicode_FromKindAndData(PyUnicode_4BYTE_KIND,
        text.data() + start, static_cast<Py_ssize_t>(count));
}
std::u32string& payload(Job& job, std::size_t index, Py_ssize_t key) {
    auto& node = job.doc.nodes.at(index);
    return key == -1 ? node.text : node.keys.at(static_cast<std::size_t>(key));
}
}

// A capsule is strongly held by executor arguments. Only cancellation may race
// with another command; the lock rejects all other concurrent private access.
static PyObject* job_impl(PyObject* args) {
    const char* operation;
    if (PyTuple_GET_SIZE(args) < 1) {
        PyErr_SetString(PyExc_TypeError, "Missing job operation"); return nullptr;
    }
    if (!PyArg_Parse(PyTuple_GET_ITEM(args, 0), "s", &operation)) return nullptr;
    PyObject* capsule = PyTuple_GET_SIZE(args) > 1 ? PyTuple_GET_ITEM(args, 1) : nullptr;
    const std::string op(operation);
    if (op == "new") {
        if (PyTuple_GET_SIZE(args) != 1) {
            PyErr_SetString(PyExc_TypeError, "new takes no arguments"); return nullptr;
        }
        try {
            std::unique_ptr<Job> job(new Job);
            auto* result = PyCapsule_New(job.get(), capsule_name, destroy);
            if (result) job.release();
            return result;
        } catch (const std::bad_alloc&) { return PyErr_NoMemory(); }
    }
    if (!capsule) { PyErr_SetString(PyExc_TypeError, "Missing job"); return nullptr; }
    auto* job = static_cast<Job*>(PyCapsule_GetPointer(capsule, capsule_name));
    if (!job) return nullptr;
    if ((op == "cancel" || op == "summary") && PyTuple_GET_SIZE(args) != 2) {
        PyErr_SetString(PyExc_TypeError, "Operation takes only a job"); return nullptr;
    }
    if (op == "cancel") { job->cancelled.store(true); Py_RETURN_NONE; }
    try {
        Lock lock(*job);
        cjson5::check_cancel(&job->cancelled);
        PyObject* value;
        Py_ssize_t index, key, start;
        if (op == "source") {
            if (!PyArg_ParseTuple(args, "sOO", &operation, &capsule, &value)) return nullptr;
            std::u32string chunk;
            if (!copy(value, chunk)) return nullptr;
            { Detached detached; job->source += chunk; }
        } else if (op == "parse") {
            Py_ssize_t depth;
            if (!PyArg_ParseTuple(args, "sOn", &operation, &capsule, &depth)) return nullptr;
            if (depth < 0) throw std::invalid_argument("Invalid depth");
            try {
                Detached detached;
                job->doc = cjson5::parse(job->source, static_cast<std::size_t>(depth), &job->cancelled);
                job->source.clear();
            } catch (const cjson5::DepthError& e) {
                return Py_BuildValue("sKKn", "depth", static_cast<unsigned long long>(e.pos),
                    static_cast<unsigned long long>(e.observed), depth);
            } catch (const cjson5::ParseError& e) {
                return Py_BuildValue("sKs", "syntax", static_cast<unsigned long long>(e.pos), e.what());
            }
        } else if (op == "summary") {
            return Py_BuildValue("Kn", static_cast<unsigned long long>(job->doc.completed.size()),
                job->doc.raw_separator == std::u32string::npos ? Py_ssize_t(-1) :
                static_cast<Py_ssize_t>(job->doc.raw_separator));
        } else if (op == "completed") {
            if (!PyArg_ParseTuple(args, "sOn", &operation, &capsule, &index)) return nullptr;
            return PyLong_FromSize_t(job->doc.completed.at(static_cast<std::size_t>(index)));
        } else if (op == "node") {
            if (!PyArg_ParseTuple(args, "sOn", &operation, &capsule, &index)) return nullptr;
            const auto& node = job->doc.nodes.at(static_cast<std::size_t>(index));
            return Py_BuildValue("iKKK", static_cast<int>(node.kind),
                static_cast<unsigned long long>(node.pos),
                static_cast<unsigned long long>(node.text.size()),
                static_cast<unsigned long long>(node.children.size()));
        } else if (op == "text") {
            if (!PyArg_ParseTuple(args, "sOnnn", &operation, &capsule, &index, &key, &start)) return nullptr;
            return slice(payload(*job, static_cast<std::size_t>(index), key), static_cast<std::size_t>(start));
        } else if (op == "edge") {
            if (!PyArg_ParseTuple(args, "sOnn", &operation, &capsule, &index, &key)) return nullptr;
            const auto& node = job->doc.nodes.at(static_cast<std::size_t>(index));
            return Py_BuildValue("KK", static_cast<unsigned long long>(node.children.at(key)),
                static_cast<unsigned long long>(node.kind == cjson5::Kind::object ? node.key_positions.at(key) : 0));
        } else if (op == "node_add") {
            const char* tag;
            if (!PyArg_ParseTuple(args, "sOs", &operation, &capsule, &tag)) return nullptr;
            cjson5::Kind kind;
            if (std::string(tag) == "o") kind = cjson5::Kind::object;
            else if (std::string(tag) == "a") kind = cjson5::Kind::array;
            else if (std::string(tag) == "s") kind = cjson5::Kind::string;
            else if (std::string(tag) == "n") kind = cjson5::Kind::integer;
            else throw std::invalid_argument("Invalid node tag");
            { Detached detached; job->doc.nodes.push_back({kind, 0, {}, {}, {}, {}}); }
        } else if (op == "edge_add") {
            Py_ssize_t child;
            if (!PyArg_ParseTuple(args, "sOnn", &operation, &capsule, &index, &child)) return nullptr;
            if (child < 0) throw std::invalid_argument("Invalid child");
            auto& node = job->doc.nodes.at(static_cast<std::size_t>(index));
            { Detached detached; node.children.push_back(static_cast<std::size_t>(child)); }
        } else if (op == "text_add") {
            if (!PyArg_ParseTuple(args, "sOnnO", &operation, &capsule, &index, &key, &value)) return nullptr;
            std::u32string chunk;
            if (!copy(value, chunk)) return nullptr;
            auto& node = job->doc.nodes.at(static_cast<std::size_t>(index));
            if (key < -1 || (key >= 0 && static_cast<std::size_t>(key) > node.keys.size()))
                throw std::invalid_argument("Invalid key index");
            { Detached detached;
              if (key >= 0 && static_cast<std::size_t>(key) == node.keys.size()) node.keys.emplace_back();
              payload(*job, static_cast<std::size_t>(index), key) += chunk; }
        } else if (op == "render") {
            PyObject *ascii, *quoted, *single, *trailing, *indent, *item, *sep;
            Py_ssize_t cap;
            if (!PyArg_ParseTuple(args, "sOOOOOOOOn", &operation, &capsule,
                &ascii, &quoted, &single, &trailing, &indent, &item, &sep, &cap)) return nullptr;
            if (!PyBool_Check(ascii) || !PyBool_Check(quoted) || !PyBool_Check(single) ||
                !PyBool_Check(trailing) || cap < 0) throw std::invalid_argument("Invalid render options");
            cjson5::EncodeOptions opts;
            opts.ensure_ascii = ascii == Py_True; opts.quote_keys = quoted == Py_True;
            opts.single_quotes = single == Py_True; opts.trailing_commas = trailing == Py_True;
            opts.pretty = indent != Py_None; opts.max_size = static_cast<std::size_t>(cap);
            if (PyLong_CheckExact(indent)) {
                opts.indent_spaces = PyLong_AsSize_t(indent);
                if (PyErr_Occurred()) return nullptr;
            } else if (indent != Py_None && !copy(indent, opts.indent, false)) return nullptr;
            opts.item_separator.clear(); opts.key_separator.clear();
            if (!copy(item, opts.item_separator, false) || !copy(sep, opts.key_separator, false)) return nullptr;
            try { Detached detached; job->output = cjson5::render(job->doc, opts, &job->cancelled); }
            catch (const cjson5::OutputSizeError&) { return PyLong_FromSsize_t(cap); }
        } else if (op == "output") {
            if (!PyArg_ParseTuple(args, "sOn", &operation, &capsule, &start)) return nullptr;
            return slice(job->output, static_cast<std::size_t>(start));
        } else throw std::invalid_argument("Unknown job operation");
        Py_RETURN_NONE;
    } catch (const std::bad_alloc&) { return PyErr_NoMemory(); }
      catch (const cjson5::Cancelled& e) { PyErr_SetString(PyExc_RuntimeError, e.what()); }
      catch (const std::exception& e) { PyErr_SetString(PyExc_ValueError, e.what()); }
      catch (...) { PyErr_SetString(PyExc_RuntimeError, "Unexpected native exception"); }
    return nullptr;
}

PyObject* cjson5_job(PyObject*, PyObject* args) {
    try { return job_impl(args); }
    catch (const std::bad_alloc&) { return PyErr_NoMemory(); }
    catch (const std::exception& error) { PyErr_SetString(PyExc_RuntimeError, error.what()); }
    catch (...) { PyErr_SetString(PyExc_RuntimeError, "Unexpected native exception"); }
    return nullptr;
}
