// Native-only storage accounting. Capacity totals are estimates, not peak RSS.
#include "encoder.hpp"
#include <algorithm>
#include <cstdlib>
#include <iostream>
#include <utility>

namespace {
std::size_t text_bytes(const std::u32string& text) {
    // Nominal capacity includes inline storage for short strings.
    return (text.capacity() + 1) * sizeof(char32_t);
}
std::u32string decimal(std::size_t number) {
    const auto text = std::to_string(number);
    return std::u32string(text.begin(), text.end());
}
}
int main(int argc, char** argv) {
    if (argc != 2) { std::cerr << "usage: cjson5_storage COUNT\n"; return 2; }
    const auto count = std::stoull(argv[1]);
    if (!count || count > 10000000) return 2;
    for (const auto* workload : {"numbers", "objects", "strings", "comments", "deep"}) {
        const std::string name(workload);
        std::u32string source;
        if (name == "comments") source = U"/*" + std::u32string(count * 64, U'x') + U"*/0";
        else if (name == "deep") {
            const auto depth = std::min<unsigned long long>(count, 512);
            source = std::u32string(depth, U'[') + U"0" + std::u32string(depth, U']');
        } else {
            source = name == "objects" ? U"{" : U"[";
            for (std::size_t i = 0; i < count; ++i) {
                if (i) source += U",";
                if (name == "objects") source += U"key" + decimal(i) + U":";
                source += name == "strings" ? U"'π😀text'" : decimal(i);
            }
            source += name == "objects" ? U"}" : U"]";
        }
        const auto doc = cjson5::parse(std::move(source));
        // Report the owned source separately, as in the original measurements.
        const auto arena = sizeof(doc) + doc.nodes.capacity() * sizeof(cjson5::ParsedNode);
        const auto output = cjson5::render(cjson5::snapshot(doc), cjson5::EncodeOptions{});
        std::cout << "{\"case\":\"" << name << "\",\"count\":" << count
                  << ",\"source_chars\":" << doc.source.size()
                  << ",\"source_capacity_bytes\":" << text_bytes(doc.source)
                  << ",\"nodes\":" << doc.nodes.size()
                  << ",\"node_size_bytes\":" << sizeof(cjson5::ParsedNode)
                  << ",\"arena_capacity_estimate_bytes\":" << arena
                  << ",\"output_chars\":" << output.size()
                  << ",\"output_capacity_bytes\":" << text_bytes(output) << "}\n";
    }
}
