#include "encoder.hpp"
#include <cstdlib>
#include <iostream>
#include <random>

namespace {
void check(bool condition) { if (!condition) std::abort(); }
template<class E, class F> void fails(F action) {
    try { action(); } catch (const E&) { return; }
    std::abort();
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
            doc.nodes[0].keys[0].push_back(static_cast<char32_t>(rng() % 0x110000));
            // Exclude surrogate pairs here; isolated escaped pairs intentionally combine.
            auto c = static_cast<char32_t>(rng() % 0x110000);
            if (c >= 0xd800 && c <= 0xdfff) c = U'\0';
            doc.nodes[1].text.push_back(c);
        }
        options.ensure_ascii = rng() % 2; options.quote_keys = rng() % 2;
        options.single_quotes = rng() % 2; options.trailing_commas = rng() % 2;
        options.pretty = rng() % 2; options.indent_spaces = rng() % 4;
        const auto text = render(doc, options);
        const auto decoded = snapshot(parse(text));
        check(decoded.nodes[1].text == doc.nodes[1].text);
        options.max_size = text.size() - 1;
        fails<OutputSizeError>([&]{ render(doc, options); });
        options.max_size = static_cast<std::size_t>(-1);
    }
    std::cout << "Native encoder checks passed (seed 20261214)\n";
}
