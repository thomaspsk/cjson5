#include "parser.hpp"
#include "unicode.hpp"
#include <cstdlib>
#include <iostream>
#include <random>

namespace {
void require(bool condition) {
    if (!condition) { std::cerr << "Native parser check failed\n"; std::exit(1); }
}
void rejected(const std::u32string& text) {
    try { cjson5::parse(text); }
    catch (const cjson5::ParseError&) { return; }
    require(false);
}
void attempt(const std::u32string& text) {
    try {
        const auto doc = cjson5::parse(text);
        require(!doc.nodes.empty() && doc.nodes.size() == doc.completed.size());
        require(doc.completed.back() == 0);
        std::vector<bool> completed(doc.nodes.size(), false);
        for (const auto i : doc.completed) {
            require(i < doc.nodes.size() && !completed[i]);
            const auto& node = doc.nodes[i];
            for (const auto child : node.children) require(child < completed.size() && completed[child]);
            if (node.kind == cjson5::Kind::object)
                require(node.children.size() == node.keys.size() && node.keys.size() == node.key_positions.size());
            completed[i] = true;
        }
    } catch (const cjson5::ParseError& e) { require(e.pos <= text.size()); }
}
}  // namespace
int main() {
    // ASY-06/07: cancellation and fresh-call recovery share native error cleanup.
    std::atomic<bool> cancel{true};
    try { cjson5::parse(U"/* large scans use this same token */[1]", 512, &cancel); require(false); }
    catch (const cjson5::Cancelled&) {}
    cancel.store(false);
    require(cjson5::parse(U"[1]", 512, &cancel).nodes.size() == 2);
    // SAFE-01/02: independent of Python, including cleanup after parse failures.
    const auto nodes = cjson5::parse(U"/*c*/{'a': [[], {}], 'b': {},}//tail").nodes;
    require(nodes.size() == 5);
    require(nodes[0].kind == cjson5::Kind::object);
    require(nodes[0].keys == std::vector<std::u32string>{U"a", U"b"});
    require(nodes[0].children == std::vector<std::size_t>{1, 4});
    const auto scalar = cjson5::parse(U"-0xFF");
    require(scalar.nodes[0].kind == cjson5::Kind::integer && scalar.nodes[0].text == U"-0xFF");
    require(cjson5::parse(U"'\\uD83D\\uDE00'").nodes[0].text == U"\U0001f600");
    require(cjson5::parse(U"'x\u2028y\u2029'").raw_separator == 2);
    require(cjson5::parse(U"{a:{},b:{}}").completed == std::vector<std::size_t>{1, 2, 0});
    const std::u32string nul = {U'[', U']', U'\0', U'[', U']'};
    rejected(nul);
    for (const auto text : {U"", U"/*", U"/**", U"[", U"{", U"[}", U"[,]", U"1e+", U"01",
                            U"{\"a\":}", U"[1,,]", U"{} []", U"[]/*", U"'\\x0'", U"'\\01'"}) rejected(text);
    cjson5::parse(std::u32string(512, U'[') + std::u32string(512, U']'));
    rejected(std::u32string(513, U'[') + std::u32string(513, U']'));
    cjson5::parse(std::u32string(10000, U'[') + U"0" + std::u32string(10000, U']'), 10000);
    // Check category table boundaries (also used by the future encoder).
    require(cjson5::identifier_start(U'π') && cjson5::identifier_start(U'\U00010400'));
    require(!cjson5::identifier_start(0x200c) && cjson5::identifier_part(0x200c));
    require(!cjson5::whitespace(0x85) && cjson5::whitespace(0x3000));

    // All prefix truncations, random lexical inputs and mutations of valid inputs.
    const std::u32string sample = U"/* lead */{\\u0061: [true,false,null,+1,-0xFF,.5,1.e-2,NaN,Infinity,'\\x41\\uD83D\\uDE00',], π: 'x\u2028y',}// end";
    for (std::size_t n = 0; n <= sample.size(); ++n) attempt(sample.substr(0, n));
    const char32_t characters[] = U"{}[],:/'\"*\\ \r\n\t_0129abefnrtuIxN+-.E\0\u2028\ud7ff\ue000\U0001f600";
    const std::u32string alphabet(characters, sizeof(characters) / sizeof(char32_t) - 1);
    std::mt19937 rng(20261214);
    for (int i = 0; i < 20000; ++i) {
        std::u32string text;
        const auto length = rng() % 256;
        for (unsigned j = 0; j < length; ++j) text.push_back(alphabet[rng() % alphabet.size()]);
        attempt(text);
        text = sample;
        for (unsigned j = 0, n = 1 + rng() % 4; j < n; ++j) {
            const auto at = rng() % text.size();
            if (rng() % 3 == 0) text.erase(at, 1);
            else text[at] = rng() % 2 ? alphabet[rng() % alphabet.size()] : rng() % 0x110000;
        }
        attempt(text);
    }
    std::cout << "Native checks, prefixes and 40000 seeded fuzz/mutation cases passed\n";
}
