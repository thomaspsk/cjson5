#include "parser.hpp"
#include "unicode.hpp"
#include <cstdlib>
#include <iostream>
#include <random>
#include <utility>

namespace {
void require(bool condition) {
    if (!condition) { std::cerr << "Native parser check failed\n"; std::exit(1); }
}
void rejected(const std::u32string& text) {
    try { cjson5::parse(text); }
    catch (const cjson5::ParseError&) { return; }
    require(false);
}
std::u32string copy(cjson5::TextView view) {
    return {view.data, view.size};
}
void attempt(const std::u32string& text) {
    try {
        const auto doc = cjson5::parse(text);
        std::vector<const cjson5::ParsedNode*> values;
        for (const auto& node : doc.nodes) {
            require(node.pos < text.size());
            if (node.container()) {
                require(node.size <= values.size());
                const auto first = values.size() - node.size;
                auto previous = node.pos;
                for (auto j = first; j < values.size(); ++j) {
                    const auto& child = *values[j];
                    require(child.pos > previous);
                    if (node.kind == cjson5::Kind::object) {
                        require(child.key.pos > previous && child.key.pos < child.pos);
                        require(doc.key(child).size <= child.pos - child.key.pos);
                    } else require(child.key.pos == std::u32string::npos);
                    previous = child.pos;
                }
                values.resize(first);
            } else require(doc.text(node).size <= text.size() - node.pos);
            values.push_back(&node);
        }
        require(values.size() == 1 && values[0]->key.pos == std::u32string::npos);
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
    auto parsed = cjson5::parse(U"/*c*/{'a': [[], {}], '\\u0062': {},}//tail");
    const auto moved = std::move(parsed);
    const auto& nodes = moved.nodes;
    require(nodes.size() == 5);
    require(nodes[4].kind == cjson5::Kind::object && nodes[4].size == 2);
    require(nodes[2].kind == cjson5::Kind::array && nodes[2].size == 2);
    require(copy(moved.key(nodes[2])) == U"a" && copy(moved.key(nodes[3])) == U"b");
    const auto scalar = cjson5::parse(U"-0xFF");
    require(scalar.nodes[0].kind == cjson5::Kind::integer && copy(scalar.text(scalar.nodes[0])) == U"-0xFF");
    const auto pair = cjson5::parse(U"'\\uD83D\\uDE00'");
    require(copy(pair.text(pair.nodes[0])) == U"\U0001f600");
    require(cjson5::parse(U"'x\u2028y\u2029'").raw_separator == 2);
    auto small = cjson5::parse(U"'x'");
    const auto relocated = std::move(small);
    require(copy(relocated.text(relocated.nodes[0])) == U"x");
    const std::u32string original = U"{\\u0061bc:'a\\0b', c:123}";
    const auto spans = cjson5::parse(original);
    require(copy(spans.key(spans.nodes[0])) == U"abc");
    require(copy(spans.text(spans.nodes[0])) == std::u32string(U"a\0b", 3));
    require(spans.text(spans.nodes[1]).data == spans.source.data() + original.find(U"123"));
    require(original[1] == U'\\');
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
