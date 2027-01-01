#define PY_SSIZE_T_CLEAN
#include <Python.h>
#include <datetime.h>
#include "parser.hpp"
#include "encoder.hpp"
#include "output.hpp"
#include <algorithm>
#include <cfenv>
#include <cfloat>
#include <cmath>
#include <cstring>
#include <memory>
#include <unordered_set>
#include <unordered_map>
#include <new>
#include <utility>

PyObject* cjson5_job(PyObject*, PyObject*);

namespace {
struct Decref { void operator()(PyObject* value) const { Py_XDECREF(value); } };
using Owned = std::unique_ptr<PyObject, Decref>;
struct Detached {
    PyThreadState* state;
    explicit Detached(bool release = true) : state(release ? PyEval_SaveThread() : nullptr) {}
    ~Detached() { if (state) PyEval_RestoreThread(state); }
};
Owned unicode(cjson5::TextView text) {
    return Owned(PyUnicode_FromKindAndData(
        PyUnicode_4BYTE_KIND, text.data, static_cast<Py_ssize_t>(text.size)));
}
Owned unicode(cjson5::BasicTextView<char16_t> text) {
    return Owned(PyUnicode_FromKindAndData(
        PyUnicode_2BYTE_KIND, text.data, static_cast<Py_ssize_t>(text.size)));
}
Owned unicode(cjson5::BasicTextView<char> text) {
    return Owned(PyUnicode_FromKindAndData(
        PyUnicode_1BYTE_KIND, text.data, static_cast<Py_ssize_t>(text.size)));
}
struct DecodePolicy {
    PyObject* supplied;
    PyObject* input;
    bool lazy;
    Owned resolved;
    DecodePolicy(PyObject* callback, PyObject* source, bool factory)
        : supplied(callback), input(source), lazy(factory) {}
    PyObject* get() {
        if (!lazy) return supplied;
        if (!resolved) {
            resolved.reset(PyObject_CallOneArg(supplied, input));
            if (!resolved) return nullptr;
            if (!PyCallable_Check(resolved.get())) {
                PyErr_SetString(PyExc_TypeError, "Decode policy factory must return a callable");
                return nullptr;
            }
        }
        return resolved.get();
    }
};
Owned callback(DecodePolicy& policy, const char* kind, PyObject* payload, std::size_t pos) {
    auto* callable = policy.get();
    if (!callable) return nullptr;
    return Owned(PyObject_CallFunction(callable, "sOn", kind, payload,
                                      static_cast<Py_ssize_t>(pos)));
}
// Only called for complete, validated numeric tokens. Keep spellings for
// hooks, large integers, exponents and any unusual floating environment.
template<class Char>
Owned number(cjson5::Kind kind, cjson5::BasicTextView<Char> view, DecodePolicy& policy,
             std::size_t pos, bool direct) {
    using cjson5::Kind;
    if (direct && view.size && view.size <= 19 &&
        (kind == Kind::integer || kind == Kind::floating)) {
        const bool negative = view.data[0] == U'-';
        const std::size_t start = negative || view.data[0] == U'+';
        const auto count = view.size - start;
        const bool hex = count > 1 && (view.data[start + 1] == U'x' || view.data[start + 1] == U'X');
        if (kind == Kind::integer && count <= 18 && !hex) {
            // Every 18-digit decimal fits signed 64 bits and stays below
            // CPython's minimum decimal conversion limit.
            long long value = 0;
            for (auto i = start; i < view.size; ++i)
                value = value * 10 + (static_cast<char32_t>(view.data[i]) - U'0');
            return Owned(PyLong_FromLongLong(negative ? -value : value));
        }
#if FLT_EVAL_METHOD == 0 && defined(FE_TONEAREST)
        if (kind == Kind::floating && count <= 16 && std::numeric_limits<double>::is_iec559 &&
            std::numeric_limits<double>::digits == 53) {
            // Without an exponent this is at most 15 digits plus a point.
            // Both operands are exactly representable. A single binary64
            // division rounds the mathematical quotient once.
            unsigned long long value = 0, divisor = 1;
            bool point = false;
            auto i = start;
            for (; i < view.size; ++i) {
                const auto c = view.data[i];
                if (c == U'.') { point = true; continue; }
                if (c == U'e' || c == U'E') break;
                value = value * 10 + (static_cast<char32_t>(c) - U'0');
                if (point) divisor *= 10;
            }
            if (i == view.size && point && std::fegetround() == FE_TONEAREST) {
                const auto result = static_cast<double>(value) / static_cast<double>(divisor);
                return Owned(PyFloat_FromDouble(negative ? -result : result));
            }
        }
#endif
    }
    auto text = unicode(view);
    if (!text) return nullptr;
    if (direct && kind == Kind::floating) return Owned(PyFloat_FromString(text.get()));
    if (direct && kind == Kind::integer && view.size <= 64)
        return Owned(PyLong_FromUnicodeObject(text.get(), 0));
    return callback(policy, kind == Kind::integer ? "integer" :
        kind == Kind::floating ? "float" : "constant", text.get(), pos);
}

template<class Char>
class StringCache {
    struct Slot { cjson5::BasicTextView<Char> text{}; Owned value; };
    Slot slots[64];
    const bool ascii;
public:
    explicit StringCache(bool known_ascii = false) : ascii(known_ascii) {}
    Owned make(cjson5::BasicTextView<Char> text) {
        // The caller proves the source and every decoded escape are ASCII.
        // Other Latin-1/wider spans retain the width-checking constructor.
        // Keep CPython's empty/single-character reuse for those small strings.
        if (sizeof(Char) == 1 && ascii && text.size > 1) {
            Owned result(PyUnicode_New(static_cast<Py_ssize_t>(text.size), 127));
            if (result) std::memcpy(PyUnicode_1BYTE_DATA(result.get()), text.data, text.size);
            return result;
        }
        return unicode(text);
    }
    std::size_t probes = 0, hits = 0;
    Owned get(cjson5::BasicTextView<Char> text) {
        if (!text.size || text.size > 64) return make(text);
        const auto index = (text.size * 17 + static_cast<std::uint32_t>(text.data[0]) * 3 +
                            static_cast<std::uint32_t>(text.data[text.size - 1])) % 64;
        auto& slot = slots[index];
        if (slot.value && slot.text.size == text.size &&
            std::equal(text.data, text.data + text.size, slot.text.data))
            return Owned(Py_NewRef(slot.value.get()));
        slot.text = text;
        slot.value = make(text);
        return Owned(Py_XNewRef(slot.value.get()));
    }
    Owned repeated(cjson5::BasicTextView<Char> text) {
        ++probes;
        if (!text.size || text.size > 64) return make(text);
        const auto index = (text.size * 17 + static_cast<std::uint32_t>(text.data[0]) * 3 +
                            static_cast<std::uint32_t>(text.data[text.size - 1])) % 64;
        auto& slot = slots[index];
        if (slot.text.size == text.size && slot.text.data &&
            std::equal(text.data, text.data + text.size, slot.text.data)) {
            ++hits;
            if (!slot.value) slot.value = make(text);
            return Owned(Py_XNewRef(slot.value.get()));
        }
        slot.text = text;
        slot.value.reset();
        return make(text);
    }
};

template<class Char>
PyObject* convert_compact(const cjson5::CompactDocument<Char>& doc, DecodePolicy& policy,
                          cjson5::BasicTextView<Char> input, bool unicode_values = sizeof(Char) > 1,
                          bool ascii_strings = false) {
    using cjson5::Kind;
    if (doc.raw_separator != std::u32string::npos &&
        !callback(policy, "warning", Py_None, doc.raw_separator)) return nullptr;
    struct Frame { Owned container, key; std::size_t remaining; };
    std::vector<Frame> stack;
    StringCache<Char> strings(ascii_strings);
    std::unique_ptr<StringCache<Char>> values;
    if (unicode_values && doc.nodes.size() >= 64) values.reset(new StringCache<Char>);
    Owned result;
    for (const auto& entry : doc.nodes) {
        if (result) throw std::logic_error("Extra decoded value");
        const auto kind = entry.kind();
        if (!stack.empty() && !stack.back().key &&
            PyDict_CheckExact(stack.back().container.get())) {
            if (kind != Kind::string) throw std::logic_error("Missing decoded key");
            stack.back().key = strings.get(doc.text(input, entry));
            if (!stack.back().key) return nullptr;
            continue;
        }
        if (kind == Kind::object || kind == Kind::array) {
            result.reset(kind == Kind::object ? PyDict_New() : PyList_New(entry.size));
            if (!result) return nullptr;
            // Allocate the exact child count once. Descendant conversion can
            // re-enter Python, so never leave NULL slots visible to the GC.
            if (kind == Kind::array) {
                for (Py_ssize_t i = 0; i < static_cast<Py_ssize_t>(entry.size); ++i)
                    PyList_SET_ITEM(result.get(), i, Py_NewRef(Py_None));
            }
            if (entry.size) {
                stack.push_back({std::move(result), nullptr, entry.size});
                continue;
            }
        } else if (kind == Kind::null) result.reset(Py_NewRef(Py_None));
        else if (kind == Kind::boolean) {
            // Validated tokens are either "true" or "false".
            result.reset(PyBool_FromLong(entry.size == 4));
        } else if (kind == Kind::string) {
            const auto span = doc.text(input, entry);
            if (!unicode_values) result = strings.get(span);
            else if (values) {
                result = values->repeated(span);
                // Reuse must justify the cache: unique-value workloads stop
                // probing after a bounded warmup, while keys keep their cache.
                if (values->probes == 64 && values->hits < 8) values.reset();
            } else result = strings.make(span);
        } else result = number(kind, doc.text(input, entry), policy, entry.pos, true);
        if (!result) return nullptr;
        // Attach each completed value immediately. Only unfinished ancestors
        // need a stack entry, even for a very wide list or object.
        while (!stack.empty()) {
            auto& parent = stack.back();
            if (parent.key) {
                if (PyDict_SetItem(parent.container.get(), parent.key.get(), result.get()) < 0)
                    return nullptr;
                parent.key.reset();
            } else {
                auto* list = parent.container.get();
                const auto index = PyList_GET_SIZE(list) - static_cast<Py_ssize_t>(parent.remaining);
                // SetItem steals the new reference and releases the placeholder.
                if (PyList_SetItem(list, index, result.release()) < 0) return nullptr;
            }
            result.reset();
            if (--parent.remaining) break;
            result = std::move(parent.container);
            stack.pop_back();
        }
    }
    if (!stack.empty() || !result) throw std::logic_error("Incomplete decoded value");
    return result.release();
}

PyObject* convert(const cjson5::ParsedDocument& doc, DecodePolicy& policy, bool direct) {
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
        else if (node.kind == Kind::string) result = unicode(doc.text(node));
        else result = number(node.kind, doc.text(node), policy, node.pos, direct);
        if (!result) return nullptr;
        values.push_back({std::move(result), &node});
    }
    if (values.size() != 1) throw std::logic_error("Invalid parsed document");
    return values.back().object.release();
}

// Match json.detect_encoding: UTF-32 BOM before UTF-16, then UTF-8 BOM,
// then the leading-NUL patterns. No codec lookup on ordinary ASCII UTF-8.
Owned normalize_binary(PyObject* input) {
    const auto* bytes = reinterpret_cast<const unsigned char*>(PyBytes_AS_STRING(input));
    const auto size = static_cast<std::size_t>(PyBytes_GET_SIZE(input));
    const char* encoding = nullptr;
    if (size >= 4 && ((bytes[0] == 0 && bytes[1] == 0 && bytes[2] == 0xfe && bytes[3] == 0xff) ||
                      (bytes[0] == 0xff && bytes[1] == 0xfe && bytes[2] == 0 && bytes[3] == 0))) encoding = "utf-32";
    else if (size >= 2 && ((bytes[0] == 0xfe && bytes[1] == 0xff) ||
                           (bytes[0] == 0xff && bytes[1] == 0xfe))) encoding = "utf-16";
    else if (size >= 3 && bytes[0] == 0xef && bytes[1] == 0xbb && bytes[2] == 0xbf) encoding = "utf-8-sig";
    else if (size >= 4) {
        if (!bytes[0]) encoding = bytes[1] ? "utf-16-be" : "utf-32-be";
        else if (!bytes[1]) encoding = bytes[2] || bytes[3] ? "utf-16-le" : "utf-32-le";
    } else if (size == 2) {
        if (!bytes[0]) encoding = "utf-16-be";
        else if (!bytes[1]) encoding = "utf-16-le";
    }
    unsigned flags = 0;
    if (!encoding) for (std::size_t i = 0; i < size; ++i) flags |= bytes[i];
    if (!encoding && !(flags & 0x80)) return Owned(Py_NewRef(input));
    return Owned(PyUnicode_Decode(reinterpret_cast<const char*>(bytes),
        static_cast<Py_ssize_t>(size), encoding ? encoding : "utf-8", "strict"));
}

Owned decoded_text(PyObject* input) {
    if (PyBytes_CheckExact(input))
        return Owned(PyUnicode_DecodeUTF8(PyBytes_AS_STRING(input), PyBytes_GET_SIZE(input), "strict"));
    return Owned(Py_NewRef(input));
}

void binary_decode_error(PyObject* error_class, PyObject* input) {
    // Only normalize source codec failures here. Callback exceptions later in
    // conversion must propagate unchanged, even if they are UnicodeDecodeError.
    if (!PyErr_ExceptionMatches(PyExc_UnicodeDecodeError)) return;
#if PY_VERSION_HEX >= 0x030C0000
    Owned original(PyErr_GetRaisedException());
#else
    PyObject *kind = nullptr, *value = nullptr, *trace = nullptr;
    PyErr_Fetch(&kind, &value, &trace);
    PyErr_NormalizeException(&kind, &value, &trace);
    Owned original(value), owned_kind(kind), owned_trace(trace);
    if (original && trace && PyException_SetTraceback(original.get(), trace) < 0) return;
#endif
    if (!original) return;
    if (!PyErr_GivenExceptionMatches(reinterpret_cast<PyObject*>(Py_TYPE(original.get())),
                                    PyExc_UnicodeDecodeError)) {
        PyErr_SetObject(reinterpret_cast<PyObject*>(Py_TYPE(original.get())), original.get());
        return;
    }
    Owned wrapped(PyObject_CallMethod(error_class, "_from_encoding_error", "OO", input, original.get()));
    if (wrapped) PyErr_SetObject(error_class, wrapped.get());
}

// The facade passes immutable text or plain ASCII bytes for direct decoding.
PyObject* decode_impl(PyObject* input, Py_ssize_t depth, PyObject* policy_arg,
                      PyObject* decode_error, PyObject* limit_error,
                      bool direct, bool strict, bool lazy) {
    bool binary = PyBytes_CheckExact(input) && direct;
    if ((!binary && !PyUnicode_Check(input)) || depth < 0 ||
        !PyCallable_Check(policy_arg) || !PyExceptionClass_Check(decode_error) ||
        !PyExceptionClass_Check(limit_error)) {
        PyErr_SetString(PyExc_TypeError, "Invalid internal decode arguments");
        return nullptr;
    }
    Owned normalized;
    PyObject* source_input = input;
    try {
        if (binary) {
            normalized = normalize_binary(input);
            if (!normalized) {
                binary_decode_error(decode_error, input);
                return nullptr;
            }
            source_input = normalized.get();
            binary = PyBytes_CheckExact(source_input);
        }
        DecodePolicy policy(policy_arg, source_input, lazy);
        auto length = binary ? PyBytes_GET_SIZE(source_input) : PyUnicode_GET_LENGTH(source_input);
        const bool compact_mode = direct && static_cast<std::size_t>(length) <=
            cjson5::CompactDocument<char>::max_length;
        bool skip_bmp = false;
        if (compact_mode && (binary || PyUnicode_KIND(source_input) == PyUnicode_1BYTE_KIND)) {
            const auto* data = binary ? PyBytes_AS_STRING(source_input) :
                reinterpret_cast<const char*>(PyUnicode_1BYTE_DATA(source_input));
            const auto size = static_cast<std::size_t>(length);
            const bool escaped = std::memchr(data, '\\', size) != nullptr;
            try {
                cjson5::CompactDocument<char> compact;
                if (!escaped) {
                    Detached detached(size > 4096);
                    compact = cjson5::parse_unescaped({data, size}, static_cast<std::size_t>(depth), strict);
                } else {
                    std::string bytes(data, size);
                    Detached detached(size > 4096);
                    compact = cjson5::parse_latin1(std::move(bytes), static_cast<std::size_t>(depth), strict);
                }
                const bool unicode_values = !binary && !PyUnicode_IS_ASCII(source_input);
                if (escaped) return convert_compact(compact, policy,
                    {compact.source.data(), compact.source.size()}, unicode_values,
                    (binary || PyUnicode_IS_ASCII(source_input)) && compact.ascii_escapes);
                return convert_compact(compact, policy, {data, size}, unicode_values,
                                       binary || PyUnicode_IS_ASCII(source_input));
            } catch (const cjson5::RequiresUnicode&) {
                // A bounded representation hint avoids allocating a full BMP
                // copy for common ASCII documents with early astral escapes.
                // False positives only select wider storage; syntax is still
                // checked by the shared parser on unchanged input.
                const auto end = std::min<std::size_t>(size, 256);
                for (std::size_t i = 0; i + 3 < end; ++i) {
                    if (data[i] == '\\' && data[i + 1] == 'u' &&
                        (data[i + 2] == 'd' || data[i + 2] == 'D') &&
                        ((data[i + 3] >= '8' && data[i + 3] <= '9') ||
                         data[i + 3] == 'a' || data[i + 3] == 'A' ||
                         data[i + 3] == 'b' || data[i + 3] == 'B')) {
                        skip_bmp = true; break;
                    }
                }
            }
        }
        if (compact_mode && !skip_bmp && !binary && PyUnicode_KIND(source_input) != PyUnicode_4BYTE_KIND) {
            std::u16string narrow;
            const auto copy = [&](const auto* data) { narrow.assign(data, data + length); };
            if (PyUnicode_KIND(source_input) == PyUnicode_1BYTE_KIND) copy(PyUnicode_1BYTE_DATA(source_input));
            else copy(PyUnicode_2BYTE_DATA(source_input));
            try {
                cjson5::CompactDocument<char16_t> compact;
                {
                    Detached detached(static_cast<std::size_t>(length) > 4096);
                    compact = cjson5::parse_bmp(std::move(narrow), static_cast<std::size_t>(depth), strict);
                }
                return convert_compact(compact, policy, {compact.source.data(), compact.source.size()});
            } catch (const cjson5::RequiresUnicode&) {}
        }
        // Oversized documents and hook-driven conversion retain the general
        // code-point representation and its character-based offsets.
        if (binary) {
            normalized = decoded_text(source_input);
            if (!normalized) return nullptr;
            source_input = normalized.get();
            policy.input = source_input;
            length = PyUnicode_GET_LENGTH(source_input);
        }
        std::u32string source;
        const auto copy = [&](const auto* data) { source.assign(data, data + length); };
        switch (PyUnicode_KIND(source_input)) {
            case PyUnicode_1BYTE_KIND: copy(PyUnicode_1BYTE_DATA(source_input)); break;
            case PyUnicode_2BYTE_KIND: copy(PyUnicode_2BYTE_DATA(source_input)); break;
            case PyUnicode_4BYTE_KIND: copy(PyUnicode_4BYTE_DATA(source_input)); break;
            default: throw std::logic_error("Invalid Unicode storage kind");
        }
        if (compact_mode) {
            cjson5::CompactDocument<char32_t> compact;
            {
                Detached detached(static_cast<std::size_t>(length) > 4096);
                compact = cjson5::parse_compact(std::move(source), static_cast<std::size_t>(depth), strict);
            }
            return convert_compact(compact, policy, {compact.source.data(), compact.source.size()});
        }
        cjson5::ParsedDocument doc;
        {
            Detached detached(static_cast<std::size_t>(length) > 4096);
            doc = cjson5::parse(std::move(source), static_cast<std::size_t>(depth), nullptr, strict);
        }
        return convert(doc, policy, direct);
    } catch (const cjson5::DepthError& error) {
        auto text = decoded_text(source_input);
        if (!text) return nullptr;
        const auto pos = error.pos;
        Owned instance(PyObject_CallFunction(limit_error, "snnOn", "max_depth", depth,
            static_cast<Py_ssize_t>(error.observed), text.get(), static_cast<Py_ssize_t>(pos)));
        if (instance) PyErr_SetObject(limit_error, instance.get());
    } catch (const cjson5::ParseError& error) {
        auto text = decoded_text(source_input);
        if (!text) return nullptr;
        const auto pos = error.pos;
        Owned instance(PyObject_CallFunction(decode_error, "sOn", error.what(), text.get(),
                                             static_cast<Py_ssize_t>(pos)));
        if (instance) PyErr_SetObject(decode_error, instance.get());
    } catch (const std::bad_alloc&) { PyErr_NoMemory(); }
    catch (const std::exception& error) { PyErr_SetString(PyExc_RuntimeError, error.what()); }
    catch (...) { PyErr_SetString(PyExc_RuntimeError, "Unexpected native exception"); }
    return nullptr;
}
PyObject* decode(PyObject*, PyObject* args) {
    PyObject *input, *policy, *decode_error, *limit_error, *direct = Py_False, *strict = Py_False, *lazy = Py_False;
    Py_ssize_t depth;
    if (!PyArg_ParseTuple(args, "OnOOO|O!O!O!:decode", &input, &depth, &policy,
                          &decode_error, &limit_error, &PyBool_Type, &direct, &PyBool_Type, &strict, &PyBool_Type, &lazy)) return nullptr;
    return decode_impl(input, depth, policy, decode_error, limit_error,
                       direct == Py_True, strict == Py_True, lazy == Py_True);
}
PyObject* decode_default(PyObject*, PyObject* const* args, Py_ssize_t count) {
    if (count != 5 || !PyBool_Check(args[4])) {
        PyErr_SetString(PyExc_TypeError, "decode_default takes input, policy factory, exceptions and strict flag");
        return nullptr;
    }
    return decode_impl(args[0], 512, args[1], args[2], args[3], true, args[4] == Py_True, true);
}
// Copy every Python payload before detaching. No borrowed graph reaches render.
bool append_unicode(PyObject* value, std::u32string& out, bool* large_unicode = nullptr) {
    if (!PyUnicode_Check(value)) {
        PyErr_SetString(PyExc_TypeError, "Snapshot text must be str");
        return false;
    }
    const auto length = PyUnicode_GetLength(value);
    if (length < 0) return false;
    if (large_unicode && length >= 65536 && !PyUnicode_IS_ASCII(value))
        *large_unicode = true;
    const auto start = out.size();
    if (static_cast<std::size_t>(length) > out.max_size() - start) throw std::bad_alloc();
    out.resize(start + static_cast<std::size_t>(length));
    const auto copy = [&](const auto* data) { std::copy_n(data, length, out.begin() + start); };
    switch (PyUnicode_KIND(value)) {
        case PyUnicode_1BYTE_KIND: copy(PyUnicode_1BYTE_DATA(value)); break;
        case PyUnicode_2BYTE_KIND: copy(PyUnicode_2BYTE_DATA(value)); break;
        case PyUnicode_4BYTE_KIND: copy(PyUnicode_4BYTE_DATA(value)); break;
        default: throw std::logic_error("Invalid Unicode storage kind");
    }
    return true;
}
// Traverse exact builtins only. The arguments keep the root alive, and this
// walk holds the GIL without calling user code. A miss discards the partial
// document and lets the facade apply its full conversion and error policies.
bool copy_builtins(PyObject* value, std::size_t max_depth, cjson5::Builtins& doc,
                   bool& large_unicode) {
    using cjson5::Kind;
    struct Frame { PyObject* container; Py_ssize_t cursor; };
    std::vector<Frame> stack;
    // Avoid a hash allocation for every shallow container. Index deeper
    // ancestors to keep cycle detection linear for large custom depth caps.
    constexpr std::size_t shallow = 16;
    std::unordered_set<PyObject*> deep;
    std::size_t wide_chars = 0;
    auto add_text = [&](PyObject* obj, Kind kind) {
        const auto length = PyUnicode_GetLength(obj);
        if (length < 0) return false;
        if (kind == Kind::string && PyUnicode_IS_ASCII(obj)) {
            if (static_cast<std::size_t>(length) > doc.ascii.max_size() - doc.ascii.size())
                throw std::bad_alloc();
            doc.ascii.append(reinterpret_cast<const char*>(PyUnicode_1BYTE_DATA(obj)),
                             static_cast<std::size_t>(length));
            doc.append({cjson5::Builtins::ascii_tag, length});
            return true;
        }
        if (kind == Kind::string && !PyUnicode_IS_ASCII(obj)) {
            // MSVC cannot bind std::max's reference parameter to CPython's bit field.
            const unsigned width = PyUnicode_KIND(obj);
            doc.text_width = std::max(doc.text_width, width);
        }
        if (!append_unicode(obj, doc.text, &large_unicode)) return false;
        if (PyUnicode_KIND(obj) == PyUnicode_4BYTE_KIND) {
            wide_chars += static_cast<std::size_t>(length);
            if (wide_chars >= 65536) large_unicode = true;
        }
        doc.append({kind, length});
        return true;
    };
    while (true) {
        if (PyDict_CheckExact(value) || PyList_CheckExact(value) || PyTuple_CheckExact(value)) {
            if (stack.size() >= max_depth) return false;
            for (std::size_t i = 0; i < shallow && i < stack.size(); ++i)
                if (stack[i].container == value) return false;
            if (stack.size() >= shallow && !deep.insert(value).second) return false;
            const bool object = PyDict_CheckExact(value);
            const auto count = object ? PyDict_GET_SIZE(value) :
                PyList_CheckExact(value) ? PyList_GET_SIZE(value) : PyTuple_GET_SIZE(value);
            if (stack.empty()) {
                const auto size = static_cast<std::size_t>(count);
                const std::size_t width = object ? 2 : 1;
                if (size > (doc.tokens.max_size() - 1) / width) throw std::bad_alloc();
                doc.tokens.reserve(1 + size * width);
            }
            doc.append({object ? Kind::object : Kind::array, count});
            stack.push_back({value, 0});
        } else if (PyUnicode_CheckExact(value)) {
            if (!add_text(value, Kind::string)) return false;
        } else if (value == Py_None) {
            doc.append({Kind::null, 0});
        } else if (PyBool_Check(value)) {
            doc.append({Kind::boolean, value == Py_True});
        } else if (PyLong_CheckExact(value)) {
            // Larger integers need the facade's interpreter digit-limit policy.
            int overflow = 0;
            const auto number = PyLong_AsLongLongAndOverflow(value, &overflow);
            if (overflow || PyErr_Occurred()) return false;
            doc.append({Kind::integer, number});
        } else if (PyFloat_CheckExact(value)) {
            const double number = PyFloat_AS_DOUBLE(value);
            if (!std::isfinite(number)) return false;
            if (!doc.try_fixed(number)) {
                Owned text(PyObject_Repr(value));
                if (!text || !add_text(text.get(), Kind::floating)) return false;
            }
        } else return false;

        while (!stack.empty()) {
            auto& frame = stack.back();
            auto* container = frame.container;
            if (PyDict_CheckExact(container)) {
                PyObject* key;
                if (PyDict_Next(container, &frame.cursor, &key, &value)) {
                    if (!PyUnicode_CheckExact(key) || !add_text(key, Kind::string)) return false;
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
            if (stack.size() > shallow) deep.erase(container);
            stack.pop_back();
        }
        if (stack.empty()) return true;
    }
}

// Exact datetime/date layouts are public CPython macros. No process-global
// datetime C API state is initialized or shared. Custom tzinfo code runs only
// with the GIL and pending graph values protected by copy_mixed.
struct NativeTimestamp {
    char data[80];
    std::size_t size = 0;
    void append(const char* source, std::size_t count) {
        if (count > sizeof(data) - size) throw std::logic_error("Invalid datetime length");
        std::memcpy(data + size, source, count);
        size += count;
    }
    void character(char value) { append(&value, 1); }
    void number(unsigned value, unsigned width) {
        char digits[std::numeric_limits<unsigned>::digits10 + 1];
        if (width > sizeof(digits)) throw std::logic_error("Invalid datetime width");
        auto* const end = digits + sizeof(digits);
        auto* start = end;
        do {
            *--start = static_cast<char>('0' + value % 10);
            value /= 10;
        } while (value);
        while (static_cast<std::size_t>(end - start) < width) *--start = '0';
        append(start, static_cast<std::size_t>(end - start));
    }
};
void append_native_ascii(cjson5::Builtins& doc, const char* data, std::size_t size) {
    if (size > doc.ascii.max_size() - doc.ascii.size()) throw std::bad_alloc();
    doc.ascii.append(data, size);
    doc.append({cjson5::Builtins::ascii_tag, static_cast<long long>(size)});
}
struct FixedOffsetCache {
    Owned zone;
    long long offset = 0;
};
bool append_datetime(PyObject* value, bool datetime, bool omit_microseconds,
                     bool utc_z, PyObject* utc, PyObject* offset_name,
                     FixedOffsetCache& fixed_offset, cjson5::Builtins& doc) {
    NativeTimestamp text;
    text.number(PyDateTime_GET_YEAR(value), 4); text.character('-');
    text.number(PyDateTime_GET_MONTH(value), 2); text.character('-');
    text.number(PyDateTime_GET_DAY(value), 2);
    if (datetime) {
        text.character('T'); text.number(PyDateTime_DATE_GET_HOUR(value), 2);
        text.character(':'); text.number(PyDateTime_DATE_GET_MINUTE(value), 2);
        text.character(':'); text.number(PyDateTime_DATE_GET_SECOND(value), 2);
        const auto micros = PyDateTime_DATE_GET_MICROSECOND(value);
        if (micros && !omit_microseconds) {
            text.character('.'); text.number(micros, 6);
        }
        auto* zone = PyDateTime_DATE_GET_TZINFO(value);
        bool aware = zone != Py_None;
        long long offset = 0;
        if (aware && zone != utc) {
            // Exact datetime.timezone is immutable and its offset is independent
            // of the date/fold. Own one last-used zone per traversal. Custom
            // tzinfo implementations still run once for every visited value.
            const bool fixed = Py_TYPE(zone) == Py_TYPE(utc);
            if (fixed && fixed_offset.zone.get() == zone) offset = fixed_offset.offset;
            else {
                Owned delta(PyObject_CallMethodNoArgs(value, offset_name));
                if (!delta) return false;
                aware = delta.get() != Py_None;
                if (aware) offset = (static_cast<long long>(PyDateTime_DELTA_GET_DAYS(delta.get())) * 86400 +
                                      PyDateTime_DELTA_GET_SECONDS(delta.get())) * 1000000 +
                                      PyDateTime_DELTA_GET_MICROSECONDS(delta.get());
                if (fixed && aware) {
                    fixed_offset.zone.reset(Py_NewRef(zone));
                    fixed_offset.offset = offset;
                }
            }
        }
        if (aware) {
            if (!offset && utc_z) text.character('Z');
            else {
                const auto sign = offset < 0 ? '-' : '+';
                if (offset < 0) offset = -offset;
                const auto seconds = offset / 1000000;
                text.character(sign); text.number(static_cast<unsigned>(seconds / 3600), 2);
                text.character(':'); text.number(static_cast<unsigned>((seconds / 60) % 60), 2);
                if (seconds % 60 || offset % 1000000) {
                    text.character(':'); text.number(static_cast<unsigned>(seconds % 60), 2);
                    if (offset % 1000000) {
                        text.character('.'); text.number(static_cast<unsigned>(offset % 1000000), 6);
                    }
                }
            }
        }
    }
    append_native_ascii(doc, text.data, text.size);
    return true;
}

bool uuid_bytes(PyObject* integer, unsigned char (&bytes)[16]) {
#if PY_VERSION_HEX >= 0x030e0000
    // Public bounded export; reject negatives and check truncation explicitly.
    const auto needed = PyLong_AsNativeBytes(integer, bytes, sizeof(bytes),
        Py_ASNATIVEBYTES_BIG_ENDIAN | Py_ASNATIVEBYTES_UNSIGNED_BUFFER | Py_ASNATIVEBYTES_REJECT_NEGATIVE);
    if (needed < 0) return false;
    if (needed <= static_cast<Py_ssize_t>(sizeof(bytes))) return true;
#else
    // Older supported runtimes use public integer operations on an exact base
    // int. No private PyLong layout or subclass arithmetic is accessed.
    static_assert(std::numeric_limits<unsigned long long>::digits == 64, "UUID halves need 64 bits");
    Owned shift(PyLong_FromLong(64));
    if (!shift) return false;
    Owned upper(PyNumber_Rshift(integer, shift.get()));
    if (!upper) return false;
    const auto high = PyLong_AsUnsignedLongLong(upper.get());
    if (!PyErr_Occurred()) {
        const auto low = PyLong_AsUnsignedLongLongMask(integer);
        if (PyErr_Occurred()) return false;
        for (unsigned i = 0; i < 8; ++i) {
            bytes[7 - i] = static_cast<unsigned char>(high >> (8 * i));
            bytes[15 - i] = static_cast<unsigned char>(low >> (8 * i));
        }
        return true;
    }
    if (!PyErr_ExceptionMatches(PyExc_OverflowError)) return false;
    PyErr_Clear();
#endif
    PyErr_SetString(PyExc_ValueError, "Invalid UUID integer");
    return false;
}

// Return 1 for a supported string conversion, 0 for an unsupported type,
// and -1 with a Python exception for conversion failure.
int append_native_string(PyObject* value, PyObject* types, FixedOffsetCache& fixed_offset,
                         cjson5::Builtins& doc) {
    if (types == Py_None) return 0;
    const bool datetime = Py_TYPE(value) == reinterpret_cast<PyTypeObject*>(PyTuple_GET_ITEM(types, 0));
    if (datetime || Py_TYPE(value) == reinterpret_cast<PyTypeObject*>(PyTuple_GET_ITEM(types, 1)))
        return append_datetime(value, datetime, PyTuple_GET_ITEM(types, 3) == Py_True,
                               PyTuple_GET_ITEM(types, 4) == Py_True, PyTuple_GET_ITEM(types, 6),
                               PyTuple_GET_ITEM(types, 10), fixed_offset, doc) ? 1 : -1;
    if (Py_TYPE(value) != reinterpret_cast<PyTypeObject*>(PyTuple_GET_ITEM(types, 2))) return 0;
    Owned integer(PyObject_GetAttr(value, PyTuple_GET_ITEM(types, 5)));
    if (!integer) return -1;
    if (!PyLong_Check(integer.get())) {
        PyErr_SetString(PyExc_TypeError, "Invalid UUID integer"); return -1;
    }
    integer.reset(PyNumber_Index(integer.get()));
    if (!integer) return -1;
    unsigned char bytes[16];
    if (!uuid_bytes(integer.get(), bytes)) return -1;
    static constexpr char digits[] = "0123456789abcdef";
    char buffer[36];
    std::size_t at = 0;
    for (unsigned i = 0; i < 16; ++i) {
        if (i == 4 || i == 6 || i == 8 || i == 10) buffer[at++] = '-';
        buffer[at++] = digits[bytes[i] >> 4];
        buffer[at++] = digits[bytes[i] & 15];
    }
    append_native_ascii(doc, buffer, sizeof(buffer));
    return 1;
}

// Snapshot field names before reading values, just like dataclasses.fields.
// Metadata and descriptors may run user code; every object here is strongly
// owned and the traversal has not borrowed any live iterator across a callback.
struct FieldNames { Owned metadata; std::vector<Owned> names; };
using FieldCache = std::unordered_map<PyObject*, FieldNames>;
Owned dataclass_items(PyObject* value, PyObject* field_kind, FieldCache& cache) {
    if (PyType_Check(value)) return Owned(Py_NewRef(Py_None));
    Owned marker(PyObject_GetAttrString(reinterpret_cast<PyObject*>(Py_TYPE(value)), "__dataclass_fields__"));
    if (!marker) {
        if (!PyErr_ExceptionMatches(PyExc_AttributeError)) return nullptr;
        PyErr_Clear();
        return Owned(Py_NewRef(Py_None));
    }
    Owned fields(PyObject_GetAttrString(value, "__dataclass_fields__"));
    if (!fields) return nullptr;
    auto cached = cache.find(fields.get());
    if (cached == cache.end()) {
        Owned values(PyObject_CallMethod(fields.get(), "values", nullptr));
        if (!values) return nullptr;
        Owned iterator(PyObject_GetIter(values.get()));
        if (!iterator) return nullptr;
        std::vector<Owned> names;
        while (true) {
            Owned field(PyIter_Next(iterator.get()));
            if (!field) {
                if (PyErr_Occurred()) return nullptr;
                break;
            }
            Owned kind(PyObject_GetAttrString(field.get(), "_field_type"));
            if (!kind) return nullptr;
            if (kind.get() != field_kind) continue;  // Exclude ClassVar/InitVar.
            Owned name(PyObject_GetAttrString(field.get(), "name"));
            if (!name) return nullptr;
            names.push_back(std::move(name));
        }
        auto* key = fields.get();
        cached = cache.emplace(key, FieldNames{std::move(fields), std::move(names)}).first;
    }
    const auto& names = cached->second.names;
    Owned items(PyList_New(static_cast<Py_ssize_t>(names.size())));
    if (!items) return nullptr;
    // Fully initialized slots remain safe if a descriptor reenters the GC.
    for (Py_ssize_t i = 0; i < static_cast<Py_ssize_t>(names.size()); ++i)
        PyList_SET_ITEM(items.get(), i, Py_NewRef(Py_None));
    for (std::size_t i = 0; i < names.size(); ++i) {
        Owned child(PyObject_GetAttr(value, names[i].get()));
        if (!child) return nullptr;
        Owned pair(PyTuple_Pack(2, names[i].get(), child.get()));
        if (!pair || PyList_SetItem(items.get(), static_cast<Py_ssize_t>(i), pair.release()) < 0) return nullptr;
    }
    return items;
}

bool copy_snapshot(PyObject* snapshot, cjson5::Document& doc, bool& large_unicode) {
    const auto count = PyList_GET_SIZE(snapshot);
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
        if (!append_unicode(text, node.text, &large_unicode)) return false;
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
            if (!append_unicode(PyList_GET_ITEM(keys, j), key, &large_unicode)) return false;
            node.keys.push_back(std::move(key));
        }
        doc.nodes.push_back(std::move(node));
    }
    return true;
}

bool validate_native_types(PyObject* types) {
    if (types != Py_None && (!PyTuple_CheckExact(types) || PyTuple_GET_SIZE(types) != 11)) {
        PyErr_SetString(PyExc_TypeError, "Invalid internal native types"); return false;
    }
    if (types != Py_None) {
        // Validate exact layouts before any datetime field macros. Keep the
        // capsule pointer local rather than initializing datetime.h's global.
        auto* api = static_cast<PyDateTime_CAPI*>(PyCapsule_Import(PyDateTime_CAPSULE_NAME, 0));
        if (!api) return false;
        if (PyTuple_GET_ITEM(types, 0) != reinterpret_cast<PyObject*>(api->DateTimeType) ||
            PyTuple_GET_ITEM(types, 1) != reinterpret_cast<PyObject*>(api->DateType) ||
            !PyType_Check(PyTuple_GET_ITEM(types, 2)) ||
            !PyBool_Check(PyTuple_GET_ITEM(types, 3)) || !PyBool_Check(PyTuple_GET_ITEM(types, 4)) ||
            !PyUnicode_CheckExact(PyTuple_GET_ITEM(types, 5)) ||
            PyUnicode_CompareWithASCIIString(PyTuple_GET_ITEM(types, 5), "int") != 0 ||
            !PyUnicode_CheckExact(PyTuple_GET_ITEM(types, 10)) ||
            PyUnicode_CompareWithASCIIString(PyTuple_GET_ITEM(types, 10), "utcoffset") != 0 ||
            PyTuple_GET_ITEM(types, 6) != api->TimeZone_UTC ||
            !PyBool_Check(PyTuple_GET_ITEM(types, 8)) || !PyBool_Check(PyTuple_GET_ITEM(types, 9))) {
            PyErr_SetString(PyExc_TypeError, "Invalid internal native types"); return false;
        }
    }
    return true;
}

// Stay on the compact traversal when a conversion is encountered. Borrow exact
// container slots only between callbacks. Before Python can run, own the current
// value and shallow-copy every pending ancestor using C++ storage (no GC-triggering
// Python allocations). Future containers keep the same fast traversal.
bool copy_mixed(PyObject* value, std::size_t max_depth, cjson5::Builtins& doc,
                bool& large_unicode, PyObject* factory, PyObject* arguments,
                bool circular, PyObject* limit_error, bool lazy) {
    using cjson5::Kind;
    struct Frame {
        PyObject* container;
        Py_ssize_t cursor = 0;
        std::size_t depth;
        bool object, replacement = false, frozen = false;
        Owned owner;
        std::vector<Owned> pending;
        std::size_t next = 0;
        Frame(PyObject* item, std::size_t level, bool mapping)
            : container(item), depth(level), object(mapping) {}
    };
    std::vector<Frame> stack, retired;
    std::vector<Owned> retained;
    std::unordered_set<PyObject*> deep;
    constexpr std::size_t shallow = 16;
    FieldCache field_cache;
    FixedOffsetCache fixed_offset;
    Owned configuration;
    PyObject *policy = nullptr, *types = Py_None;
    if (!lazy) {
        configuration.reset(PyTuple_Pack(2, factory, arguments));
        if (!configuration) return false;
        policy = factory;
        types = arguments;
    }
    std::size_t depth = 0, replacements = 0, wide_chars = 0;
    auto text = [&](PyObject* item, Kind kind) {
        if (!PyUnicode_Check(item)) {
            PyErr_SetString(PyExc_TypeError, "Conversion must return text"); return false;
        }
        const auto length = PyUnicode_GET_LENGTH(item);
        if (kind == Kind::string && PyUnicode_IS_ASCII(item)) {
            append_native_ascii(doc, reinterpret_cast<const char*>(PyUnicode_1BYTE_DATA(item)),
                                static_cast<std::size_t>(length));
        } else {
            if (kind == Kind::string && !PyUnicode_IS_ASCII(item)) {
                const unsigned width = PyUnicode_KIND(item);
                doc.text_width = std::max(doc.text_width, width);
            }
            if (!append_unicode(item, doc.text, &large_unicode)) return false;
            if (PyUnicode_KIND(item) == PyUnicode_4BYTE_KIND) {
                wide_chars += static_cast<std::size_t>(length);
                if (wide_chars >= 65536) large_unicode = true;
            }
            doc.append({kind, length});
        }
        return true;
    };
    auto freeze = [&]() {
        const bool borrowed = std::any_of(stack.begin(), stack.end(),
            [](const Frame& frame) { return !frame.owner; });
        if (borrowed || stack.empty()) retained.push_back(Owned(Py_NewRef(value)));
        // First protect every container; then copy their unvisited slots. No
        // decrefs or Python allocations occur until all borrowed state is safe.
        for (auto& frame : stack)
            if (!frame.owner) frame.owner.reset(Py_NewRef(frame.container));
        for (auto& frame : stack) {
            if (frame.replacement || frame.frozen) continue;
            frame.frozen = true;
            auto* container = frame.container;
            if (frame.object) {
                PyObject *key, *child;
                auto cursor = frame.cursor;
                while (PyDict_Next(container, &cursor, &key, &child)) {
                    frame.pending.push_back(Owned(Py_NewRef(key)));
                    frame.pending.push_back(Owned(Py_NewRef(child)));
                }
            } else {
                const auto count = PyList_Check(container) ? PyList_GET_SIZE(container) : PyTuple_GET_SIZE(container);
                frame.pending.reserve(static_cast<std::size_t>(count - frame.cursor));
                for (auto i = frame.cursor; i < count; ++i)
                    frame.pending.push_back(Owned(Py_NewRef(PyList_Check(container) ?
                        PyList_GET_ITEM(container, i) : PyTuple_GET_ITEM(container, i))));
            }
            // Distinguish a frozen empty remainder from a borrowed frame.
            frame.next = 0;
        }
    };
    auto setup = [&]() {
        freeze();
        if (configuration) return true;
        configuration.reset(PyObject_CallOneArg(factory, arguments));
        if (!configuration) return false;
        if (!PyTuple_CheckExact(configuration.get()) || PyTuple_GET_SIZE(configuration.get()) != 2 ||
            !PyCallable_Check(PyTuple_GET_ITEM(configuration.get(), 0))) {
            PyErr_SetString(PyExc_TypeError, "Invalid internal conversion factory result"); return false;
        }
        policy = PyTuple_GET_ITEM(configuration.get(), 0);
        types = PyTuple_GET_ITEM(configuration.get(), 1);
        return validate_native_types(types);
    };
    auto call = [&](const char* kind, PyObject* item) {
        return Owned(PyObject_CallFunction(policy, "sO", kind, item));
    };
    auto enter = [&](PyObject* item) {
        if (!circular) return true;
        for (std::size_t i = 0; i < shallow && i < stack.size(); ++i)
            if (stack[i].container == item) {
                PyErr_SetString(PyExc_ValueError, "Circular reference detected"); return false;
            }
        if (stack.size() >= shallow && !deep.insert(item).second) {
            PyErr_SetString(PyExc_ValueError, "Circular reference detected"); return false;
        }
        return true;
    };
    while (true) {
        const bool dict = PyDict_Check(value), list = PyList_Check(value), tuple = PyTuple_Check(value);
        Owned fields;
        if (!dict && !list && !tuple && !PyUnicode_Check(value) &&
            !PyLong_Check(value) && !PyFloat_Check(value) && value != Py_None) {
            const bool initialized = static_cast<bool>(configuration);
            if (!initialized && !setup()) return false;
            if (types != Py_None && PyTuple_GET_ITEM(types, 8) == Py_True) {
                // Recheck mutable UUID type slots on every value. The normal
                // member descriptor + generic lookup cannot invoke Python;
                // replaced properties/__getattribute__/__getattr__ still can.
                const bool date = reinterpret_cast<PyObject*>(Py_TYPE(value)) == PyTuple_GET_ITEM(types, 1);
                const bool datetime = reinterpret_cast<PyObject*>(Py_TYPE(value)) == PyTuple_GET_ITEM(types, 0);
                bool callback_free = date || (datetime &&
                    (PyDateTime_DATE_GET_TZINFO(value) == Py_None ||
                     PyDateTime_DATE_GET_TZINFO(value) == PyTuple_GET_ITEM(types, 6)));
                if (reinterpret_cast<PyObject*>(Py_TYPE(value)) == PyTuple_GET_ITEM(types, 2) &&
                    Py_TYPE(value)->tp_getattro == PyObject_GenericGetAttr) {
                    auto* descriptor = PyDict_GetItemWithError(Py_TYPE(value)->tp_dict, PyTuple_GET_ITEM(types, 5));
                    if (!descriptor && PyErr_Occurred()) return false;
                    callback_free = descriptor && Py_TYPE(descriptor) == &PyMemberDescr_Type;
                }
                if (initialized && !callback_free) freeze();
                const auto native = append_native_string(value, types, fixed_offset, doc);
                if (native < 0) return false;
                if (native > 0) goto advance;
                // Detect cycles before descriptor/metadata callbacks.
                if (circular) for (const auto& frame : stack) if (frame.container == value) {
                    PyErr_SetString(PyExc_ValueError, "Circular reference detected"); return false;
                }
                fields = dataclass_items(value, PyTuple_GET_ITEM(types, 7), field_cache);
                if (!fields) return false;
            }
        }
        if (dict || list || tuple || (fields && fields.get() != Py_None)) {
            if (depth >= max_depth) {
                if (!setup()) return false;
                Owned error(PyObject_CallFunction(limit_error, "sKK", "max_depth",
                    static_cast<unsigned long long>(max_depth), static_cast<unsigned long long>(depth + 1)));
                if (error) PyErr_SetObject(limit_error, error.get());
                return false;
            }
            if (!enter(value)) return false;
            const bool object = dict || static_cast<bool>(fields);
            const auto count = fields ? PyList_GET_SIZE(fields.get()) : dict ? PyDict_GET_SIZE(value) :
                list ? PyList_GET_SIZE(value) : PyTuple_GET_SIZE(value);
            bool convert_keys = static_cast<bool>(fields);
            if (dict) {
                Py_ssize_t cursor = 0;
                PyObject *key, *child;
                // Keys are validated before child callbacks, matching the
                // shallow-snapshot policy even when a bad key occurs last.
                while (PyDict_Next(value, &cursor, &key, &child))
                    if (!PyUnicode_Check(key)) { convert_keys = true; break; }
            }
            stack.emplace_back(value, depth, object);
            if (fields) {
                auto& frame = stack.back();
                frame.owner.reset(Py_NewRef(value));
                frame.frozen = true;
                for (Py_ssize_t i = 0; i < count; ++i) {
                    auto* pair = PyList_GET_ITEM(fields.get(), i);
                    frame.pending.push_back(Owned(Py_NewRef(PyTuple_GET_ITEM(pair, 0))));
                    frame.pending.push_back(Owned(Py_NewRef(PyTuple_GET_ITEM(pair, 1))));
                }
                retained.push_back(std::move(fields));
            }
            if (convert_keys) {
                if (!setup()) return false;
                auto& frame = stack.back();
                for (std::size_t i = 0; i < frame.pending.size(); i += 2) {
                    auto* key = frame.pending[i].get();
                    if (PyUnicode_Check(key)) continue;
                    Owned converted;
                    if (types != Py_None && PyTuple_GET_ITEM(types, 9) == Py_True) {
                        cjson5::Builtins temporary;
                        const auto native = append_native_string(key, types, fixed_offset, temporary);
                        if (native < 0) return false;
                        if (native > 0) converted.reset(PyUnicode_DecodeASCII(
                            temporary.ascii.data(), temporary.ascii.size(), nullptr));
                        else converted = call("key", key);
                    } else converted = call("key", key);
                    if (!converted || !PyUnicode_Check(converted.get())) {
                        if (converted) PyErr_SetString(PyExc_TypeError, "Conversion must return text");
                        return false;
                    }
                    retained.push_back(std::move(frame.pending[i]));
                    frame.pending[i] = std::move(converted);
                }
            }
            if (doc.tokens.empty()) {
                const std::size_t width = object ? 2 : 1;
                if (static_cast<std::size_t>(count) > (doc.tokens.max_size() - 1) / width) throw std::bad_alloc();
                doc.tokens.reserve(1 + static_cast<std::size_t>(count) * width);
            }
            doc.append({object ? Kind::object : Kind::array, count});
        } else if (PyUnicode_Check(value)) {
            if (!text(value, Kind::string)) return false;
        } else if (value == Py_None) doc.append({Kind::null, 0});
        else if (PyBool_Check(value)) doc.append({Kind::boolean, value == Py_True});
        else if (PyLong_CheckExact(value)) {
            int overflow = 0;
            const auto number = PyLong_AsLongLongAndOverflow(value, &overflow);
            if (PyErr_Occurred()) return false;
            if (!overflow) doc.append({Kind::integer, number});
            else {
                if (!setup()) return false;
                auto spelling = call("number", value);
                if (!spelling || !text(spelling.get(), Kind::floating)) return false;
            }
        } else if (PyFloat_CheckExact(value) && std::isfinite(PyFloat_AS_DOUBLE(value))) {
            if (!doc.try_fixed(PyFloat_AS_DOUBLE(value))) {
                Owned spelling(PyObject_Repr(value));
                if (!spelling || !text(spelling.get(), Kind::floating)) return false;
            }
        } else if (PyLong_Check(value) || PyFloat_Check(value)) {
            if (!setup()) return false;
            auto spelling = call("number", value);
            if (!spelling || !text(spelling.get(), Kind::floating)) return false;
        } else {
            if (!setup() || !enter(value)) return false;
            if (replacements >= 512) {
                PyErr_SetString(PyExc_RecursionError, "Too many consecutive default replacements"); return false;
            }
            auto replacement = call("default", value);
            if (!replacement) return false;
            stack.emplace_back(value, depth, false);
            stack.back().replacement = true;
            stack.back().owner.reset(Py_NewRef(value));
            value = replacement.get();
            retained.push_back(std::move(replacement));
            ++replacements;
            continue;
        }
advance:
        while (!stack.empty()) {
            auto& frame = stack.back();
            if (!frame.replacement) {
                if (frame.owner) {
                    if (frame.next < frame.pending.size()) {
                        if (frame.object && !text(frame.pending[frame.next++].get(), Kind::string)) return false;
                        value = frame.pending[frame.next++].get();
                        depth = frame.depth + 1;
                        replacements = 0;
                        break;
                    }
                } else if (frame.object) {
                    PyObject* key;
                    if (PyDict_Next(frame.container, &frame.cursor, &key, &value)) {
                        if (!text(key, Kind::string)) return false;
                        depth = frame.depth + 1;
                        replacements = 0;
                        break;
                    }
                } else {
                    auto* container = frame.container;
                    const auto count = PyList_Check(container) ? PyList_GET_SIZE(container) : PyTuple_GET_SIZE(container);
                    if (frame.cursor < count) {
                        value = PyList_Check(container) ? PyList_GET_ITEM(container, frame.cursor) :
                            PyTuple_GET_ITEM(container, frame.cursor);
                        ++frame.cursor;
                        depth = frame.depth + 1;
                        replacements = 0;
                        break;
                    }
                }
            }
            if (circular && stack.size() > shallow) deep.erase(frame.container);
            // Delay decrefs until the graph is fully copied: finalizers can run
            // Python too, and must never invalidate a later borrowed frame.
            if (frame.owner) retired.push_back(std::move(frame));
            stack.pop_back();
        }
        if (stack.empty()) return true;
    }
}

PyObject* encode_impl(PyObject* args, bool direct) {
    PyObject *snapshot, *ascii, *quote_keys, *single, *trailing, *indent;
    PyObject *item_sep, *key_sep, *limit_error;
    Py_ssize_t cap = PY_SSIZE_T_MAX, depth = 0;
    PyObject *conversion = Py_None, *types = Py_None, *circular = Py_True, *binary = Py_False, *lazy = Py_False;
    if (direct) {
        if (!PyArg_ParseTuple(args, "OnOOOOOOOnO|OOO!O!O!:try_encode", &snapshot, &depth, &ascii,
                              &quote_keys, &single, &trailing, &indent, &item_sep, &key_sep,
                              &cap, &limit_error, &conversion, &types, &PyBool_Type, &circular, &PyBool_Type, &binary, &PyBool_Type, &lazy))
            return nullptr;
    } else if (!PyArg_ParseTuple(args, "OOOOOOOOnO|O!:encode", &snapshot, &ascii, &quote_keys,
                          &single, &trailing, &indent, &item_sep, &key_sep, &cap,
                          &limit_error, &PyBool_Type, &binary)) return nullptr;
    if ((!direct && !PyList_CheckExact(snapshot)) || depth < 0 ||
        !PyBool_Check(ascii) || !PyBool_Check(quote_keys) ||
        !PyBool_Check(single) || !PyBool_Check(trailing) || cap < 0 ||
        !PyExceptionClass_Check(limit_error)) {
        PyErr_SetString(PyExc_TypeError, "Invalid internal encode arguments");
        return nullptr;
    }
    if ((conversion != Py_None && !PyCallable_Check(conversion)) ||
        (lazy == Py_True ? conversion == Py_None :
         (types != Py_None && (!PyTuple_CheckExact(types) || PyTuple_GET_SIZE(types) != 11)))) {
        PyErr_SetString(PyExc_TypeError, "Invalid internal conversion arguments"); return nullptr;
    }
    if (lazy != Py_True && !validate_native_types(types)) return nullptr;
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
        } else if (indent != Py_None && !append_unicode(indent, opts.indent)) return nullptr;
        opts.item_separator.clear();
        opts.key_separator.clear();
        if (!append_unicode(item_sep, opts.item_separator) ||
            !append_unicode(key_sep, opts.key_separator)) return nullptr;
        bool large_unicode = false;
        std::string output;
        std::u32string wide_output;
        std::u16string bmp_output;
        unsigned native_width = 0;
        // Avoid a UTF-8 round trip for large unescaped Unicode fields.
        bool wide = false, small_builtin = false;
        auto render = [&](const auto& doc) {
            wide = binary != Py_True && !opts.ensure_ascii && large_unicode;
            Detached detached(!small_builtin);
            if (wide) wide_output = cjson5::render(doc, opts);
            else output = cjson5::render_utf8(doc, opts);
        };
        if (direct) {
            cjson5::Builtins doc;
            if (!(conversion == Py_None ?
                    copy_builtins(snapshot, static_cast<std::size_t>(depth), doc, large_unicode) :
                    copy_mixed(snapshot, static_cast<std::size_t>(depth), doc, large_unicode,
                               conversion, types, circular == Py_True, limit_error, lazy == Py_True))) {
                if (PyErr_Occurred()) return nullptr;
                Py_RETURN_NONE;
            }
            small_builtin = doc.tokens.size() <= 64 && doc.text.size() <= 4096 &&
                doc.ascii.size() <= 4096 - doc.text.size() && !opts.pretty &&
                opts.item_separator.size() <= 4 && opts.key_separator.size() <= 4;
            // Render owned code units at the source width. Python strings are
            // constructed only after detaching ends; no Python buffer is borrowed.
            if (binary != Py_True && !opts.ensure_ascii && doc.text_width) {
                native_width = doc.text_width;
                Detached detached(!small_builtin);
                if (native_width == 1) output = cjson5::render_latin1(doc, opts);
                else if (native_width == 2) bmp_output = cjson5::render_bmp(doc, opts);
                else { wide_output = cjson5::render(doc, opts); wide = true; }
            } else render(doc);
        } else {
            cjson5::Document doc;
            if (!copy_snapshot(snapshot, doc, large_unicode)) return nullptr;
            render(doc);
        }
        if (native_width == 1) {
            if (output.size() > static_cast<std::size_t>(PY_SSIZE_T_MAX)) throw std::bad_alloc();
            return unicode(cjson5::BasicTextView<char>{output.data(), output.size()}).release();
        }
        if (native_width == 2) {
            if (bmp_output.size() > static_cast<std::size_t>(PY_SSIZE_T_MAX)) throw std::bad_alloc();
            return unicode(cjson5::BasicTextView<char16_t>{bmp_output.data(), bmp_output.size()}).release();
        }
        if (wide) return unicode({wide_output.data(), wide_output.size()}).release();
        if (output.size() > static_cast<std::size_t>(PY_SSIZE_T_MAX)) throw std::bad_alloc();
        if (binary == Py_True) return PyBytes_FromStringAndSize(output.data(), static_cast<Py_ssize_t>(output.size()));
        return PyUnicode_DecodeUTF8(output.data(), static_cast<Py_ssize_t>(output.size()), nullptr);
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

// Fused default encode: one walk of the Python object graph emitting JSON
// straight through the same Output writer the two-stage path uses, so
// escaping, number formatting and separator policy keep one source of truth.
// The accept/reject set matches copy_builtins exactly: anything it rejects
// (cycles beyond the shallow scan, depth > 512, non-builtin containers,
// non-str keys, overflowing ints, non-finite floats, unpaired surrogates)
// returns false and the caller falls back to the facade slow path.
// `large` reports documents beyond the fused size gate (more than 64 nodes
// or 4096 string characters): those take the two-stage route in
// encode_default, which releases the GIL for the render phase, matching the
// configured path. The walk itself holds borrowed container pointers, so
// the GIL must not be released inside it.
bool encode_fused_default(PyObject* value, std::string& output, bool& large) {
    large = false;
    cjson5::EncodeOptions options;  // Default identity: ensure_ascii, spaced separators.
    options.max_size = static_cast<std::size_t>(PY_SSIZE_T_MAX);
    // Prechecked=true mirrors the proven render path: max_size is PY_SSIZE_T_MAX
    // and cancel is null, so the per-write poll/room checks are vacuous and the
    // bulk quoted_ascii fast path becomes available.
    cjson5::Output<std::string, true, false> out(options, nullptr);
    struct Frame { PyObject* container; Py_ssize_t cursor; bool first; };
    std::vector<Frame> stack;
    // Avoid a hash allocation for every shallow container. Index deeper
    // ancestors to keep cycle detection linear for large custom depth caps.
    constexpr std::size_t shallow = 16;
    constexpr std::size_t max_depth = 512;
    std::unordered_set<PyObject*> deep;
    std::u32string scratch, literal;
    // Size gate mirroring the configured path's small_builtin condition
    // (at most 64 tokens and 4096 string characters). Documents beyond it
    // set `large` and abort the walk; encode_default then runs the
    // two-stage route, whose render phase releases the GIL.
    std::size_t nodes = 0, text_chars = 0;
    constexpr std::size_t max_nodes = 64, max_chars = 4096;

    // Mirrors copy_builtins::add_text plus the renderer's write_string:
    // ASCII takes the checked-ASCII writer; wider strings widen once into
    // scratch. Py_UCS4 storage is uint32_t, not char32_t, so wide strings
    // are copied by value rather than read through a cast pointer.
    auto emit_string = [&](PyObject* obj, bool key) -> bool {
        const auto length = PyUnicode_GetLength(obj);
        if (length < 0) return false;
        text_chars += static_cast<std::size_t>(length);
        if (text_chars > max_chars) { large = true; return false; }
        if (PyUnicode_IS_ASCII(obj)) {
            out.quoted_ascii(reinterpret_cast<const char*>(PyUnicode_1BYTE_DATA(obj)),
                             static_cast<std::size_t>(length));
            if (key) out.separator(options.key_separator);
            return true;
        }
        scratch.clear();
        if (!append_unicode(obj, scratch)) return false;
        const cjson5::TextView view{scratch.data(), scratch.size()};
        if (key) out.key(view);
        else out.quoted(view);
        return true;
    };

    while (true) {
        if (++nodes > max_nodes) { large = true; return false; }
        if (PyDict_CheckExact(value) || PyList_CheckExact(value) || PyTuple_CheckExact(value)) {
            if (stack.size() >= max_depth) return false;
            for (std::size_t i = 0; i < shallow && i < stack.size(); ++i)
                if (stack[i].container == value) return false;
            if (stack.size() >= shallow && !deep.insert(value).second) return false;
            const bool object = PyDict_CheckExact(value);
            out.ascii(object ? U'{' : U'[');
            stack.push_back({value, 0, true});
        } else if (PyUnicode_CheckExact(value)) {
            if (!emit_string(value, false)) return false;
        } else if (value == Py_None) {
            out.add(U"null");
        } else if (PyBool_Check(value)) {
            if (value == Py_True) out.add(U"true");
            else out.add(U"false");
        } else if (PyLong_CheckExact(value)) {
            // Larger integers need the facade's interpreter digit-limit policy.
            int overflow = 0;
            const auto number = PyLong_AsLongLongAndOverflow(value, &overflow);
            if (overflow || PyErr_Occurred()) return false;
            out.integer(number);
        } else if (PyFloat_CheckExact(value)) {
            const auto number = PyFloat_AS_DOUBLE(value);
            if (!std::isfinite(number)) return false;
            unsigned long long coefficient;
            bool negative;
            unsigned places;
            if (cjson5::fixed_decimal(number, coefficient, negative, places)) {
                out.decimal(coefficient, negative, places);
            } else {
                Owned text(PyObject_Repr(value));
                if (!text) return false;
                literal.clear();
                if (!append_unicode(text.get(), literal)) return false;
                cjson5::validate_literal(literal);
                out.add(literal);
            }
        } else return false;

        while (!stack.empty()) {
            auto& frame = stack.back();
            auto* container = frame.container;
            if (PyDict_CheckExact(container)) {
                PyObject* key;
                if (PyDict_Next(container, &frame.cursor, &key, &value)) {
                    out.item(frame.first, stack.size());
                    frame.first = false;
                    if (!PyUnicode_CheckExact(key) || !emit_string(key, true)) return false;
                    break;
                }
            } else if (PyList_CheckExact(container)) {
                if (frame.cursor < PyList_GET_SIZE(container)) {
                    out.item(frame.first, stack.size());
                    frame.first = false;
                    value = PyList_GET_ITEM(container, frame.cursor);
                    ++frame.cursor;
                    break;
                }
            } else if (frame.cursor < PyTuple_GET_SIZE(container)) {
                out.item(frame.first, stack.size());
                frame.first = false;
                value = PyTuple_GET_ITEM(container, frame.cursor);
                ++frame.cursor;
                break;
            }
            if (stack.size() > shallow) deep.erase(container);
            out.close(PyDict_CheckExact(container), frame.first, stack.size() - 1);
            stack.pop_back();
        }
        if (stack.empty()) break;
    }
    output = out.finish();
    return true;
}


// The Python facade has already checked the full default-option identities.
// A small vectorcall entry avoids rebuilding/parsing a fifteen-item arg tuple.
PyObject* encode_default(PyObject*, PyObject* const* args, Py_ssize_t count) {
    if (count != 3) {
        PyErr_SetString(PyExc_TypeError, "encode_default takes value, limit exception and bytes flag");
        return nullptr;
    }
    auto* limit_error = args[1];
    if (!PyExceptionClass_Check(limit_error) || !PyBool_Check(args[2])) {
        PyErr_SetString(PyExc_TypeError, "Invalid internal default encode arguments");
        return nullptr;
    }
    try {
        std::string output;
        bool large = false;
        if (!encode_fused_default(args[0], output, large)) {
            if (!large) {
                if (PyErr_Occurred()) return nullptr;
                Py_RETURN_NONE;
            }
            // Large-document route preserved from the two-stage path: snapshot
            // under the GIL, then release it for the render phase, exactly as
            // encode_impl gates on small_builtin. The pretty/separator terms of
            // that condition are constant-true for the default identity.
            cjson5::Builtins doc;
            bool large_unicode = false;
            if (!copy_builtins(args[0], 512, doc, large_unicode)) {
                if (PyErr_Occurred()) return nullptr;
                Py_RETURN_NONE;
            }
            const bool small_builtin = doc.tokens.size() <= 64 &&
                doc.text.size() <= 4096 &&
                doc.ascii.size() <= 4096 - doc.text.size();
            cjson5::EncodeOptions options;  // Default identity, as in the walker.
            options.max_size = static_cast<std::size_t>(PY_SSIZE_T_MAX);
            { Detached detached(!small_builtin); output = cjson5::render_utf8(doc, options); }
        }
        if (output.size() > static_cast<std::size_t>(PY_SSIZE_T_MAX)) throw std::bad_alloc();
        return args[2] == Py_True ?
            PyBytes_FromStringAndSize(output.data(), static_cast<Py_ssize_t>(output.size())) :
            PyUnicode_DecodeUTF8(output.data(), static_cast<Py_ssize_t>(output.size()), nullptr);
    } catch (const cjson5::OutputSizeError& error) {
        Owned limit(PyLong_FromSize_t(error.limit));
        Owned observed(PyLong_FromSize_t(error.limit + 1));
        if (!limit || !observed) return nullptr;
        Owned instance(PyObject_CallFunction(limit_error, "sOO", "max_size", limit.get(), observed.get()));
        if (instance) PyErr_SetObject(limit_error, instance.get());
    } catch (const std::bad_alloc&) { PyErr_NoMemory(); }
    catch (const std::invalid_argument& error) { PyErr_SetString(PyExc_ValueError, error.what()); }
    catch (const cjson5::ParseError& error) { PyErr_SetString(PyExc_ValueError, error.what()); }
    catch (const std::exception& error) { PyErr_SetString(PyExc_RuntimeError, error.what()); }
    catch (...) { PyErr_SetString(PyExc_RuntimeError, "Unexpected native exception"); }
    return nullptr;
}

PyMethodDef methods[] = {
    {"decode_default", _PyCFunction_CAST(decode_default), METH_FASTCALL, "Private default-option decode entry."},
    {"encode_default", _PyCFunction_CAST(encode_default), METH_FASTCALL, "Private default-option encode entry."},
    {"try_encode", try_encode, METH_VARARGS, "Encode a graph into compact native tokens, with optional lazy conversion."},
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
