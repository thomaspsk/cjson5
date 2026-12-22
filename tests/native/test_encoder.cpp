#include "encoder.hpp"
#include <algorithm>
#include <cstdlib>
#include <iostream>
#include <random>

namespace {
void check(bool condition) { if (!condition) std::abort(); }
template<class E, class F> void fails(F action) {
    try { action(); } catch (const E&) { return; }
    std::abort();
}
void check_widths(const cjson5::Builtins& fields, const cjson5::EncodeOptions& options,
                  const std::u32string& expected) {
    const auto fits = [&](char32_t maximum) {
        return std::all_of(expected.begin(), expected.end(),
                           [&](char32_t c) { return c <= maximum; });
    };
    if (fits(0xff)) {
        const auto text = cjson5::render_latin1(fields, options);
        check(text.size() == expected.size());
        for (std::size_t i = 0; i < text.size(); ++i)
            check(static_cast<unsigned char>(text[i]) == expected[i]);
    } else fails<std::invalid_argument>([&]{ cjson5::render_latin1(fields, options); });
    if (fits(0xffff)) {
        const auto text = cjson5::render_bmp(fields, options);
        check(std::u32string(text.begin(), text.end()) == expected);
    } else fails<std::invalid_argument>([&]{ cjson5::render_bmp(fields, options); });
}

}
int main() {
    using namespace cjson5;
    EncodeOptions options;
    const auto original = snapshot(parse(U"{é:['a\\x00',null,true,false,1,-0.0,NaN],x:{}}"));
    check(render(original, options) ==
          U"{\"\\u00e9\": [\"a\\u0000\", null, true, false, 1, -0.0, NaN], \"x\": {}}");
    options.pretty = true; options.indent_spaces = 2;
    options.quote_keys = false; options.trailing_commas = true; options.single_quotes = true;
    auto encoded = render(original, options);
    check(parse(encoded).nodes.size() == original.nodes.size());
    for (std::size_t cap = 0; cap < encoded.size(); ++cap) {
        options.max_size = cap;
        fails<OutputSizeError>([&]{ render(original, options); });
    }
    options.max_size = encoded.size();
    check(render(original, options) == encoded);
    options.indent_spaces = options.max_size;
    fails<OutputSizeError>([&]{ render(original, options); });
    options = EncodeOptions{};
    auto unicode = snapshot(parse(U"{a:'π😀\\ud800'}"));
    options.ensure_ascii = false;
    const auto unicode_size = render(unicode, options).size();
    check(render_utf8(unicode, options) == u8"{\"a\": \"π😀\\ud800\"}");
    for (std::size_t cap = 0; cap < unicode_size; ++cap) {
        options.max_size = cap;
        fails<OutputSizeError>([&]{ render_utf8(unicode, options); });
    }
    options.max_size = unicode_size;
    check(render_utf8(unicode, options) == u8"{\"a\": \"π😀\\ud800\"}");
    options = EncodeOptions{};
    Builtins compact{{{Kind::array, 3}, {Kind::integer, -123}, {Kind::floating, 4},
                      {Kind::object, 1}, {Kind::string, 1}, {Kind::string, 1}}, U"-0.0x😀"};
    options.ensure_ascii = false;
    const auto expected = U"[-123, -0.0, {\"x\": \"😀\"}]";
    check(render(compact, options) == expected);
    options.max_size = std::u32string(expected).size();
    check(render_utf8(compact, options) == u8"[-123, -0.0, {\"x\": \"😀\"}]");
    for (auto cap = options.max_size; cap > 0; --cap) {
        options.max_size = cap - 1;
        fails<OutputSizeError>([&]{ render_utf8(compact, options); });
    }
    options = EncodeOptions{};
    for (const auto& invalid : std::vector<Builtins>{
            {{}, {}}, {{{Kind::object, 1}, {Kind::null, 0}}, {}},
            {{{Kind::array, -1}}, {}}, {{{Kind::array, 1}}, {}},
            {{{Kind::string, -1}}, {}}, {{{Kind::string, 2}}, U"x"},
            {{{Kind::string, 0}}, U"x"}, {{{Kind::null, 0}, {Kind::null, 0}}, {}}}) {
        fails<std::invalid_argument>([&]{ render_utf8(invalid, options); });
        fails<std::invalid_argument>([&]{ render_latin1(invalid, options); });
        fails<std::invalid_argument>([&]{ render_bmp(invalid, options); });
    }
    compact.text[2] = U'/';
    fails<ParseError>([&]{ render(compact, options); });
    Builtins numbers;
    numbers.append({Kind::array, 7});
    for (const auto x : {0.0, -0.0, 0.1, -0.0039062500000000035, 562949953421312.25,
                         562949953421312.75, 9007199254740991.0})
        check(numbers.try_fixed(x));
    for (const auto x : {0.001, 9007199254740992.0, std::numeric_limits<double>::infinity(),
                         std::numeric_limits<double>::quiet_NaN()})
        check(!numbers.try_fixed(x));
    check(numbers.text.empty() && numbers.tokens.size() == 8);
    check(render_utf8(numbers, options) ==
          "[0.0, -0.0, 0.1, -0.0039062500000000035, 562949953421312.2, "
          "562949953421312.8, 9007199254740991.0]");
    options.max_size = render_utf8(numbers, options).size();
    check(render(numbers, options).size() == options.max_size);
    --options.max_size;
    fails<OutputSizeError>([&]{ render_utf8(numbers, options); });
    options = EncodeOptions{};
    for (const auto& invalid : std::vector<Builtins>{
            {{{Builtins::positive_decimal + 20, 1}}, {}},
            {{{Builtins::negative_decimal + 1, -1}}, {}},
            {{{Builtins::ascii_tag, -1}}, {}}, {{{Builtins::ascii_tag, 33}}, {}},
            {{{Builtins::ascii_tag, 1}}, {}}}) {
        fails<std::invalid_argument>([&]{ render_utf8(invalid, options); });
        fails<std::invalid_argument>([&]{ render_latin1(invalid, options); });
        fails<std::invalid_argument>([&]{ render_bmp(invalid, options); });
    }
    Builtins boundary{{{Kind::array, 5}, {Kind::integer, -8388609}, {Kind::integer, -8388608},
                       {Kind::integer, -8388607}, {Kind::integer, 8388607},
                       {Kind::integer, 8388608}}, {}};
    check(boundary.overflow.size() == 3);
    check(render_utf8(boundary, options) == "[-8388609, -8388608, -8388607, 8388607, 8388608]");
    boundary.overflow.push_back(42);
    fails<std::invalid_argument>([&]{ render(boundary, options); });
    boundary.overflow.resize(2);
    fails<std::invalid_argument>([&]{ render_utf8(boundary, options); });
    Builtins mixed{{{Kind::object, 2}, {Builtins::ascii_tag, 1}, {Kind::string, 1},
                    {Kind::string, 1}, {Builtins::ascii_tag, 3}}, U"πx"};
    mixed.ascii = std::string("ab\0c", 4);
    check(render_utf8(mixed, options) == "{\"a\": \"\\u03c0\", \"x\": \"b\\u0000c\"}");
    mixed.ascii.push_back('d');
    fails<std::invalid_argument>([&]{ render(mixed, options); });
    mixed.ascii.resize(4);
    mixed.ascii[0] = static_cast<char>(0xff);
    fails<std::invalid_argument>([&]{ render_utf8(mixed, options); });
    for (const auto size : {33, 65535, 65536, 65537}) {
        Builtins ascii;
        ascii.append({Builtins::ascii_tag, size});
        ascii.ascii.assign(size, 'a');
        for (const auto invalid : {0x80, 0xff}) {
            ascii.ascii.back() = static_cast<char>(invalid);
            fails<std::invalid_argument>([&]{ render_utf8(ascii, options); });
            fails<std::invalid_argument>([&]{ render(ascii, options); });
            fails<std::invalid_argument>([&]{ render_latin1(ascii, options); });
            fails<std::invalid_argument>([&]{ render_bmp(ascii, options); });
        }
        ascii.ascii.back() = '\n';
        const auto escaped = "\"" + std::string(size - 1, 'a') + "\\n\"";
        check(render_utf8(ascii, options) == escaped);
        check(render(ascii, options) == std::u32string(escaped.begin(), escaped.end()));
        options.max_size = escaped.size() - 1;
        fails<OutputSizeError>([&]{ render_utf8(ascii, options); });
        fails<OutputSizeError>([&]{ render(ascii, options); });
        options = EncodeOptions{};
    }
    // Differential limits exercise prevalidated and per-write paths, including
    // UTF-8 byte counts that differ from the character-based output cap.
    for (const auto count : {0, 1, 15, 22, 31, 32, 33, 255, 256, 257, 4096, 65537}) {
        for (const auto special : {U'"', U'\\', U'\0', U'\n', U'é', U'😀', static_cast<char32_t>(0xd800), U'\u2028'}) {
            Document reference;
            std::u32string value(static_cast<std::size_t>(count), U'x');
            value.insert(value.begin() + count / 2, special);
            reference.nodes.push_back({Kind::string, value, {}, {}});
            Builtins input{{{Kind::string, static_cast<long long>(value.size())}}, value};
            for (bool ascii : {false, true}) for (bool single : {false, true}) {
                options = EncodeOptions{}; options.ensure_ascii = ascii; options.single_quotes = single;
                const auto wide = render(reference, options);
                const auto bytes = render_utf8(reference, options);
                for (const auto cap : {std::size_t{0}, wide.size() - 1, wide.size(), wide.size() + 1,
                                       wide.size() * 16 + 256}) {
                    options.max_size = cap;
                    if (cap < wide.size()) {
                        fails<OutputSizeError>([&]{ render(input, options); });
                        fails<OutputSizeError>([&]{ render_utf8(input, options); });
                        // For ASCII spelling every transport must enforce the same cap.
                        if (ascii) {
                            fails<OutputSizeError>([&]{ render_latin1(input, options); });
                            fails<OutputSizeError>([&]{ render_bmp(input, options); });
                        }
                    } else {
                        check(render(input, options) == wide);
                        check(render_utf8(input, options) == bytes);
                        check_widths(input, options, wide);
                    }
                }
            }
        }
    }
    // An abandoned ASCII spelling must not leak its tentative suffix, even
    // when the retry grows the buffer or follows an empty string.
    for (const auto count : {0, 1, 15, 22, 31, 32, 33, 255, 256, 257, 4096, 65537}) {
        for (const auto special : {char{0}, '\b', '\f', '\n', '\r', '\t', '"', '\\', char{0x1f}}) {
            Builtins input;
            input.append({Kind::array, 3});
            std::string value(static_cast<std::size_t>(count), 'x');
            value.insert(value.begin() + count / 2, special);
            input.append({Builtins::ascii_tag, static_cast<long long>(value.size())});
            input.append({Builtins::ascii_tag, 0}); input.append({Builtins::ascii_tag, 4});
            input.ascii = value + "tail";
            Document reference;
            reference.nodes.push_back({Kind::array, {}, {1, 2, 3}, {}});
            reference.nodes.push_back({Kind::string, {value.begin(), value.end()}, {}, {}});
            reference.nodes.push_back({Kind::string, {}, {}, {}});
            reference.nodes.push_back({Kind::string, U"tail", {}, {}});
            options = EncodeOptions{};
            check(render(input, options) == render(reference, options));
            check(render_utf8(input, options) == render_utf8(reference, options));
        }
    }
    options = EncodeOptions{};
    for (const auto invalid : {char32_t{0x110000}, char32_t{0xffffffff}}) {
        Builtins fields{{{Kind::string, 1}}, std::u32string(1, invalid)};
        fields.text_width = 1;
        fails<std::invalid_argument>([&]{ render(fields, options); });
        fails<std::invalid_argument>([&]{ render_latin1(fields, options); });
        fails<std::invalid_argument>([&]{ render_bmp(fields, options); });
    }
    options = EncodeOptions{};
    auto deep = snapshot(parse(std::u32string(10000, U'[') + U"null" + std::u32string(10000, U']'), 10000));
    check(render(deep, options).size() == 20004);
    auto bad = original;
    bad.nodes[0].children[0] = 0;
    fails<std::invalid_argument>([&]{ render(bad, options); });
    bad = original; bad.nodes[0].keys.clear();
    fails<std::invalid_argument>([&]{ render(bad, options); });
    bad = snapshot(parse(U"1")); bad.nodes[0].text = U"1//";
    fails<std::invalid_argument>([&]{ render(bad, options); });
    bad.nodes[0].text = U"1 ";
    fails<std::invalid_argument>([&]{ render(bad, options); });
    std::atomic<bool> cancel{true};
    const auto cancel_doc = snapshot(parse(U"{a:['x',1]}"));
    fails<Cancelled>([&]{ render(cancel_doc, EncodeOptions{}, &cancel); });
    cancel.store(false);
    check(!render(cancel_doc, EncodeOptions{}, &cancel).empty());
    std::mt19937 rng(20261214);
    // Bounded randomized Unicode, sizes, key rules, options and failure recovery.
    for (int iteration = 0; iteration < 20000; ++iteration) {
        Document doc;
        doc.nodes.push_back({Kind::object, {}, {1}, {U""}});
        doc.nodes.push_back({Kind::string, {}, {}, {}});
        for (int j = 0, n = rng() % 40; j < n; ++j) {
            const auto alphabet = iteration % 4 ? 0x110000 : 128;
            doc.nodes[0].keys[0].push_back(static_cast<char32_t>(rng() % alphabet));
            // Exclude surrogate pairs here; isolated escaped pairs intentionally combine.
            auto c = static_cast<char32_t>(rng() % alphabet);
            if (c >= 0xd800 && c <= 0xdfff) c = U'\0';
            doc.nodes[1].text.push_back(c);
        }
        options.ensure_ascii = rng() % 2; options.quote_keys = rng() % 2;
        options.single_quotes = rng() % 2; options.trailing_commas = rng() % 2;
        options.pretty = rng() % 2; options.indent_spaces = rng() % 4;
        const auto text = render(doc, options);
        const auto& key = doc.nodes[0].keys[0];
        const auto& value = doc.nodes[1].text;
        Builtins fields{{{Kind::object, 1}, {Kind::string, static_cast<long long>(key.size())},
                         {Kind::string, static_cast<long long>(value.size())}}, key + value};
        check(render(fields, options) == text);
        check_widths(fields, options, text);
        check(render_utf8(fields, options) == render_utf8(doc, options));
        if (iteration % 4 == 0) {
            Builtins ascii;
            ascii.append({Kind::object, 1});
            ascii.append({Builtins::ascii_tag, static_cast<long long>(key.size())});
            ascii.append({Builtins::ascii_tag, static_cast<long long>(value.size())});
            ascii.ascii.assign(key.begin(), key.end());
            ascii.ascii.append(value.begin(), value.end());
            check(render(ascii, options) == text);
            check(render_utf8(ascii, options) == render_utf8(doc, options));
            options.max_size = text.size() - 1;
            fails<OutputSizeError>([&]{ render_utf8(ascii, options); });
            fails<OutputSizeError>([&]{ render(ascii, options); });
            options.max_size = static_cast<std::size_t>(-1);
        }
        const auto decoded = snapshot(parse(text));
        check(decoded.nodes[1].text == doc.nodes[1].text);
        options.max_size = text.size() - 1;
        fails<OutputSizeError>([&]{ render(doc, options); });
        options.max_size = static_cast<std::size_t>(-1);
    }
    std::cout << "Native encoder checks passed (seed 20261214)\n";
}
