// Standalone diagnostic; includes the real binding, never linked into the package.
#include "python.cpp"
#include <array>
#include <chrono>
#include <functional>
#include <iostream>

cjson5::CompactDocument<char> scan(std::string input) {
    return cjson5::parse_latin1(std::move(input), 512, true);
}
cjson5::CompactDocument<char16_t> scan(std::u16string input) {
    return cjson5::parse_bmp(std::move(input), 512, true);
}
cjson5::CompactDocument<char32_t> scan(std::u32string input) {
    return cjson5::parse_compact(std::move(input), 512, true);
}
template<class Char>
void measure(PyObject* text, PyObject* wire, PyObject* factory,
             PyObject* decode_error, PyObject* limit_error, const char* name) {
    const auto length = static_cast<std::size_t>(PyUnicode_GET_LENGTH(text));
    std::basic_string<Char> input;
    const auto copy = [&](const auto* data) { input.assign(data, data + length); };
    switch (PyUnicode_KIND(text)) {
        case PyUnicode_1BYTE_KIND: copy(PyUnicode_1BYTE_DATA(text)); break;
        case PyUnicode_2BYTE_KIND: copy(PyUnicode_2BYTE_DATA(text)); break;
        case PyUnicode_4BYTE_KIND: copy(PyUnicode_4BYTE_DATA(text)); break;
    }
    const bool escaped = input.find(static_cast<Char>('\\')) != input.npos;
    const bool ascii = PyUnicode_IS_ASCII(text);
    auto parse = [&] {
        Detached detached(length > 4096);
        return scan(input);  // Includes copying required for owned wide/escaped input.
    };
    auto doc = parse();
    cjson5::BasicTextView<Char> view{doc.source.data(), doc.source.size()};
    volatile std::size_t consumed = 0;
    std::array<std::function<void()>, 5> calls = {{
        [&] { auto fresh = parse(); consumed += fresh.nodes.size(); },
        [&] {
            DecodePolicy policy(factory, text, true);
            bool ascii_spans = ascii && !escaped;
#ifdef CJSON5_ASCII_ESCAPES
            ascii_spans = ascii && doc.ascii_escapes;
#endif
            Owned value(convert_compact(doc, policy, view, !ascii, ascii_spans));
            if (!value) throw std::runtime_error("Conversion failed");
        },
        [&] { Owned value(normalize_binary(wire)); if (!value) throw std::runtime_error("Normalization failed"); },
        [&] { Owned value(decode_impl(text, 512, factory, decode_error, limit_error, true, true, true)); if (!value) throw std::runtime_error("Decode failed"); },
        [&] { Owned value(decode_impl(wire, 512, factory, decode_error, limit_error, true, true, true)); if (!value) throw std::runtime_error("Decode failed"); }
    }};
    using Clock = std::chrono::steady_clock;
    std::array<std::size_t, 5> loops;
    std::array<std::vector<double>, 5> samples;
    for (std::size_t phase = 0; phase < calls.size(); ++phase) {
        std::size_t count = 1; double seconds;
        do {
            const auto start = Clock::now();
            for (std::size_t i = 0; i < count; ++i) calls[phase]();
            seconds = std::chrono::duration<double>(Clock::now() - start).count();
            if (seconds < .01) count *= 2;
        } while (seconds < .01);
        loops[phase] = std::max<std::size_t>(1, static_cast<std::size_t>(count * .05 / seconds));
    }
    for (int round = 0; round < 7; ++round) for (std::size_t i = 0; i < calls.size(); ++i) {
        const auto phase = round % 2 ? calls.size()-1-i : i;
        const auto start = Clock::now();
        for (std::size_t n = 0; n < loops[phase]; ++n) calls[phase]();
        samples[phase].push_back(std::chrono::duration<double, std::micro>(Clock::now()-start).count()/loops[phase]);
    }
    std::cout << "{\"case\":\"" << name << "\",\"chars\":" << length << ",\"nodes\":" << doc.nodes.size() << ",\"phases\":{";
    const char* names[] = {"owned_parse_and_cleanup", "construction_and_cleanup", "binary_normalization_and_cleanup", "native_text_decode_and_cleanup", "native_bytes_decode_and_cleanup"};
    for (std::size_t phase = 0; phase < calls.size(); ++phase) {
        if (phase) std::cout << ',';
        std::cout << '"' << names[phase] << "\":{\"loops\":" << loops[phase] << ",\"samples_us\":[";
        for (std::size_t i = 0; i < samples[phase].size(); ++i) { if (i) std::cout << ','; std::cout << samples[phase][i]; }
        std::cout << "]}";
    }
    std::cout << "}}\n";
}
int main(int argc, char** argv) {
    if (argc != 4) return 2;
    Py_Initialize();
    int code = 0;
    {
        Owned path(PyUnicode_FromFormat("%s/src", argv[1]));
        Owned bench(PyUnicode_FromString(argv[2]));
        PyList_Insert(PySys_GetObject("path"), 0, path.get());
        PyList_Insert(PySys_GetObject("path"), 0, bench.get());
        Owned module(PyImport_ImportModule("decoding_strings"));
        Owned package(PyImport_ImportModule("cjson5"));
        Owned fixtures(module ? PyObject_CallMethod(module.get(), "fixtures", nullptr) : nullptr);
        auto* text = fixtures ? PyDict_GetItemString(fixtures.get(), argv[3]) : nullptr;
        Owned wire(text ? PyUnicode_AsUTF8String(text) : nullptr);
        Owned factory(package ? PyObject_GetAttrString(package.get(), "_decode_policy") : nullptr);
        Owned error(package ? PyObject_GetAttrString(package.get(), "JSON5DecodeError") : nullptr);
        Owned limit(package ? PyObject_GetAttrString(package.get(), "JSON5LimitError") : nullptr);
        if (!wire || !factory || !error || !limit) { PyErr_Print(); return 2; }
        try {
            switch (PyUnicode_KIND(text)) {
                case PyUnicode_1BYTE_KIND: measure<char>(text, wire.get(), factory.get(), error.get(), limit.get(), argv[3]); break;
                case PyUnicode_2BYTE_KIND: measure<char16_t>(text, wire.get(), factory.get(), error.get(), limit.get(), argv[3]); break;
                case PyUnicode_4BYTE_KIND: measure<char32_t>(text, wire.get(), factory.get(), error.get(), limit.get(), argv[3]); break;
            }
        } catch (const std::exception& error) { PyErr_Print(); std::cerr << error.what() << '\n'; code = 1; }
    }
    Py_Finalize(); return code;
}
