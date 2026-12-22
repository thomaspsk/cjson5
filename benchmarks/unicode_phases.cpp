// Standalone diagnostic only: reuse the actual binding traversal and renderer.
// Not compiled into the package. Each phase excludes the Python facade/transport.
#include "../src/native/python.cpp"
#include <array>
#include <chrono>
#include <functional>
#include <iostream>

namespace {
using Clock = std::chrono::steady_clock;
volatile std::size_t consumed = 0;
}
int main(int argc, char** argv) {
    if (argc != 3) return 2;
    Py_Initialize();
    int result = 0;
    {
        Owned path(PyUnicode_DecodeFSDefault(argv[1]));
        Owned paths(PySys_GetObject("path") ? Py_NewRef(PySys_GetObject("path")) : nullptr);
        Owned source(PyUnicode_FromFormat("%s/src", argv[1]));
        Owned benchmark(PyUnicode_FromFormat("%s/benchmarks", argv[1]));
        if (!path || !paths || !source || !benchmark ||
            PyList_Insert(paths.get(), 0, source.get()) < 0 ||
            PyList_Insert(paths.get(), 0, benchmark.get()) < 0) return 2;
        Owned fixtures(PyImport_ImportModule("unicode_encoding"));
        Owned encoder(PyImport_ImportModule("cjson5._encoder"));
        Owned package(PyImport_ImportModule("cjson5"));
        Owned workloads(fixtures ? PyObject_CallMethod(fixtures.get(), "workloads", nullptr) : nullptr);
        auto* pair = workloads ? PyDict_GetItemString(workloads.get(), argv[2]) : nullptr;
        Owned factory(encoder ? PyObject_GetAttrString(encoder.get(), "_fast_setup") : nullptr);
        Owned error(package ? PyObject_GetAttrString(package.get(), "JSON5LimitError") : nullptr);
        if (!pair || !factory || !error) { PyErr_Print(); return 2; }
        auto* graph = PyTuple_GET_ITEM(pair, 0);
        auto* flags = PyTuple_GET_ITEM(pair, 1);
        auto* utc = PyDict_GetItemString(flags, "utc_z");
        Owned arguments(PyTuple_Pack(6, Py_None, Py_False, Py_True, Py_True, Py_False, utc ? utc : Py_False));
        if (!arguments) { PyErr_Print(); return 2; }
        cjson5::EncodeOptions options;
        options.ensure_ascii = false;
        options.item_separator = U",";
        options.key_separator = U":";
        options.max_size = static_cast<std::size_t>(PY_SSIZE_T_MAX);
        auto copy = [&](cjson5::Builtins& document) {
            bool wide = false;
            if (!copy_mixed(graph, 512, document, wide, factory.get(), arguments.get(), true, error.get(), true)) {
                PyErr_Print(); throw std::runtime_error("Traversal failed");
            }
        };
        struct Result {
            std::string bytes;
            std::u16string bmp;
            std::u32string wide;
            unsigned width = 0;
            std::size_t size() const { return width == 2 ? bmp.size() : width == 4 ? wide.size() : bytes.size(); }
        };
        auto render = [&](const cjson5::Builtins& document) {
            const bool tiny = document.tokens.size() <= 64 && document.text.size() <= 4096 &&
                document.ascii.size() <= 4096 - document.text.size();
            Result result;
            Detached detached(!tiny);
#ifdef CJSON5_NATIVE_TEXT
            result.width = document.text_width;
            if (result.width == 1) result.bytes = cjson5::render_latin1(document, options);
            else if (result.width == 2) result.bmp = cjson5::render_bmp(document, options);
            else if (result.width == 4) result.wide = cjson5::render(document, options);
            else result.bytes = cjson5::render_utf8(document, options);
#else
            result.bytes = cjson5::render_utf8(document, options);
#endif
            return result;
        };
        auto make_str = [&](const Result& result) {
            if (!result.width) return PyUnicode_DecodeUTF8(result.bytes.data(), static_cast<Py_ssize_t>(result.bytes.size()), nullptr);
            if (result.width == 1) return PyUnicode_FromKindAndData(PyUnicode_1BYTE_KIND, result.bytes.data(), static_cast<Py_ssize_t>(result.bytes.size()));
            if (result.width == 2) return PyUnicode_FromKindAndData(PyUnicode_2BYTE_KIND, result.bmp.data(), static_cast<Py_ssize_t>(result.bmp.size()));
            return PyUnicode_FromKindAndData(PyUnicode_4BYTE_KIND, result.wide.data(), static_cast<Py_ssize_t>(result.wide.size()));
        };
        try {
            cjson5::Builtins document;
            copy(document);
            const auto output = render(document);
            Owned text(make_str(output));
            Py_ssize_t wire_size = 0;
            const auto* wire = text ? PyUnicode_AsUTF8AndSize(text.get(), &wire_size) : nullptr;
            if (!wire) { PyErr_Print(); return 2; }
            Owned hashlib(PyImport_ImportModule("hashlib"));
            Owned digest(hashlib ? PyObject_CallMethod(hashlib.get(), "sha256", "y#", wire, wire_size) : nullptr);
            Owned fingerprint(digest ? PyObject_CallMethod(digest.get(), "hexdigest", nullptr) : nullptr);
            if (!fingerprint) { PyErr_Print(); return 2; }
            std::array<std::function<void()>, 5> calls = {{
                [&] { cjson5::Builtins fresh; copy(fresh); consumed += fresh.tokens.size(); },
                [&] { consumed += render(document).size(); },
                [&] { Owned text(make_str(output));
                      if (!text) throw std::runtime_error("UTF-8 result conversion failed");
                      consumed += static_cast<std::size_t>(PyUnicode_GET_LENGTH(text.get())); },
                [&] { Owned bytes(PyBytes_FromStringAndSize(wire, wire_size));
                      if (!bytes) throw std::runtime_error("Bytes result conversion failed");
                      consumed += static_cast<std::size_t>(PyBytes_GET_SIZE(bytes.get())); },
                [&] { cjson5::Builtins fresh; copy(fresh); consumed += render(fresh).size(); }
            }};
            std::array<std::size_t, 5> loops;
            std::array<std::vector<double>, 5> samples;
            for (std::size_t phase = 0; phase < calls.size(); ++phase) {
                std::size_t count = 1;
                double seconds;
                do {
                    const auto start = Clock::now();
                    for (std::size_t i = 0; i < count; ++i) calls[phase]();
                    seconds = std::chrono::duration<double>(Clock::now() - start).count();
                    if (seconds < .01) count *= 2;
                } while (seconds < .01);
                loops[phase] = std::max<std::size_t>(1, static_cast<std::size_t>(count * .05 / seconds));
            }
            for (int round = 0; round < 5; ++round) for (int index = 0; index < 5; ++index) {
                const auto phase = static_cast<std::size_t>(round % 2 ? 4 - index : index);
                const auto start = Clock::now();
                for (std::size_t i = 0; i < loops[phase]; ++i) calls[phase]();
                samples[phase].push_back(std::chrono::duration<double, std::micro>(Clock::now() - start).count() / loops[phase]);
            }
            std::cout << "{\"case\":\"" << argv[2] << "\",\"bytes\":" << wire_size << ",\"native_width\":" << output.width
                      << ",\"sha256\":\"" << PyUnicode_AsUTF8(fingerprint.get()) << "\",\"tokens\":" << document.tokens.size()
                      << ",\"ascii_bytes\":" << document.ascii.size() << ",\"wide_units\":" << document.text.size()
                      << ",\"phases\":{";
            const char* names[] = {"traversal", "rendering", "result_str", "result_bytes", "combined"};
            for (std::size_t phase = 0; phase < 5; ++phase) {
                if (phase) std::cout << ',';
                std::cout << '"' << names[phase] << "\":{\"loops\":" << loops[phase] << ",\"samples_us\":[";
                for (std::size_t i = 0; i < 5; ++i) { if (i) std::cout << ','; std::cout << samples[phase][i]; }
                std::cout << "]}";
            }
            std::cout << "}}\n";
        } catch (const std::exception& failure) {
            std::cerr << failure.what() << '\n'; result = 1;
        }
    }
    Py_Finalize();
    return result;
}
