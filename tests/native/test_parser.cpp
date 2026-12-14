#include "parser.hpp"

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
}  // namespace

int main() {
    // SAFE-01/02: independent of Python, including cleanup after parse failures.
    const auto nodes = cjson5::parse(U"/*c*/{'a': [[], {}], 'b': {},}//tail");
    require(nodes.size() == 5);
    require(nodes[0].kind == cjson5::Kind::object);
    require(nodes[0].keys == std::vector<std::u32string>{U"a", U"b"});
    require(nodes[0].children == std::vector<std::size_t>{1, 4});
    const std::u32string nul = {U'[', U']', U'\0', U'[', U']'};
    rejected(nul);
    for (const auto text : {U"", U"/*", U"/**", U"[", U"{", U"[}", U"[,]",
                            U"{\"a\":}", U"[[],,]", U"{} []", U"[]/*"}) rejected(text);
    cjson5::parse(std::u32string(512, U'[') + std::u32string(512, U']'));
    rejected(std::u32string(513, U'[') + std::u32string(513, U']'));

    // Truncate every token boundary and run deterministic malformed-input fuzzing.
    const std::u32string sample = U"/* lead */{'key': [[], {},], 'other': {},}// end";
    for (std::size_t n = 0; n <= sample.size(); ++n) {
        try { cjson5::parse(sample.substr(0, n)); }
        catch (const cjson5::ParseError&) {}
    }
    const char32_t characters[] = U"{}[],:/'\"*\\ \r\n\t_0a\0\u2028\ud7ff\ue000\U0001f600";
    const std::u32string alphabet(characters, sizeof(characters) / sizeof(char32_t) - 1);
    std::mt19937 rng(20261214);
    for (int i = 0; i < 20000; ++i) {
        std::u32string text;
        const auto length = rng() % 256;
        for (unsigned j = 0; j < length; ++j) text.push_back(alphabet[rng() % alphabet.size()]);
        try { cjson5::parse(text); }
        catch (const cjson5::ParseError&) {}
    }
    std::cout << "Native checks and 20000 seeded fuzz cases passed\n";
}
