// Standalone diagnostic: actual parser/converter, not compiled into the package.
#include "../src/native/python.cpp"
#include <array>
#include <chrono>
#include <functional>
#include <iostream>
int main(int argc, char** argv) {
    if (argc != 3) return 2;
    Py_Initialize();
    int code = 0;
    {
        Owned path(PyUnicode_FromFormat("%s/src", argv[1]));
        Owned bench(PyUnicode_FromFormat("%s/benchmarks", argv[1]));
        PyList_Insert(PySys_GetObject("path"), 0, path.get());
        PyList_Insert(PySys_GetObject("path"), 0, bench.get());
        Owned module(PyImport_ImportModule("decoding"));
        Owned package(PyImport_ImportModule("cjson5"));
        Owned fixtures(module ? PyObject_CallMethod(module.get(), "workloads", nullptr) : nullptr);
        auto* text = fixtures ? PyDict_GetItemString(fixtures.get(), argv[2]) : nullptr;
        Owned wire(text ? PyUnicode_AsASCIIString(text) : nullptr);
        Owned factory(package ? PyObject_GetAttrString(package.get(), "_decode_policy") : nullptr);
        Owned decode_error(package ? PyObject_GetAttrString(package.get(), "JSON5DecodeError") : nullptr);
        Owned limit_error(package ? PyObject_GetAttrString(package.get(), "JSON5LimitError") : nullptr);
        if (!wire || !factory || !decode_error || !limit_error) { PyErr_Print(); return 2; }
        const cjson5::BasicTextView<char> input{PyBytes_AS_STRING(wire.get()), static_cast<std::size_t>(PyBytes_GET_SIZE(wire.get()))};
        auto parse = [&] {
            Detached detached(input.size > 4096);
            return cjson5::parse_unescaped(input, 512, true);
        };
        auto construct = [&](const cjson5::CompactDocument<char>& doc, DecodePolicy& policy) {
#ifdef CJSON5_ASCII_CONSTRUCTION
            return convert_compact(doc, policy, input, false, true);
#else
            return convert_compact(doc, policy, input, false);
#endif
        };
        try {
            auto doc = parse();
            volatile std::size_t consumed = 0;
            std::array<std::function<void()>, 3> calls = {{
                [&] { auto fresh = parse(); consumed += fresh.nodes.size(); },
                [&] { DecodePolicy policy(factory.get(), wire.get(), true); Owned value(construct(doc, policy)); if (!value) throw std::runtime_error("Conversion failed"); },
                [&] { Owned value(decode_impl(wire.get(), 512, factory.get(), decode_error.get(), limit_error.get(), true, true, true)); if (!value) throw std::runtime_error("Decode failed"); }
            }};
            using Clock = std::chrono::steady_clock;
            std::array<std::size_t, 3> loops;
            std::array<std::vector<double>, 3> samples;
            for (std::size_t phase = 0; phase < 3; ++phase) {
                std::size_t count = 1; double seconds;
                do {
                    const auto start = Clock::now();
                    for (std::size_t i = 0; i < count; ++i) calls[phase]();
                    seconds = std::chrono::duration<double>(Clock::now() - start).count();
                    if (seconds < .01) count *= 2;
                } while (seconds < .01);
                loops[phase] = std::max<std::size_t>(1, static_cast<std::size_t>(count * .05 / seconds));
            }
            for (int round = 0; round < 5; ++round) for (int i = 0; i < 3; ++i) {
                const auto phase = static_cast<std::size_t>(round % 2 ? 2-i : i);
                const auto start = Clock::now();
                for (std::size_t n = 0; n < loops[phase]; ++n) calls[phase]();
                samples[phase].push_back(std::chrono::duration<double, std::micro>(Clock::now()-start).count()/loops[phase]);
            }
            std::cout << "{\"case\":\"" << argv[2] << "\",\"bytes\":" << input.size << ",\"nodes\":" << doc.nodes.size() << ",\"phases\":{";
            const char* names[] = {"parsing", "construction_and_cleanup", "native_decode_and_cleanup"};
            for (std::size_t phase = 0; phase < 3; ++phase) {
                if (phase) std::cout << ',';
                std::cout << '"' << names[phase] << "\":{\"loops\":" << loops[phase] << ",\"samples_us\":[";
                for (std::size_t i = 0; i < 5; ++i) { if (i) std::cout << ','; std::cout << samples[phase][i]; }
                std::cout << "]}";
            }
            std::cout << "}}\n";
        } catch (const std::exception& error) { PyErr_Print(); std::cerr << error.what() << '\n'; code=1; }
    }
    Py_Finalize(); return code;
}
