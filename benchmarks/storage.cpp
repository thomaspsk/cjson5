// Native-only storage accounting. Capacity totals are estimates, not peak RSS.
#include "encoder.hpp"
#include <algorithm>
#include <cstdlib>
#include <iostream>

namespace {
std::size_t text_bytes(const std::u32string& text) {
    // Includes inline capacity already present in sizeof(Node)/string. This
    // intentionally conservative capacity estimate is not allocator accounting.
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
        const auto doc = cjson5::parse(source);
        auto arena = sizeof(doc) + doc.nodes.capacity() * sizeof(cjson5::Node)
            + doc.completed.capacity() * sizeof(std::size_t);
        for (const auto& node : doc.nodes) {
            arena += text_bytes(node.text) + node.children.capacity() * sizeof(std::size_t)
                + node.keys.capacity() * sizeof(std::u32string)
                + node.key_positions.capacity() * sizeof(std::size_t);
            for (const auto& key : node.keys) arena += text_bytes(key);
        }
        const auto output = cjson5::render(doc, cjson5::EncodeOptions{});
        std::cout << "{\"case\":\"" << name << "\",\"count\":" << count
                  << ",\"source_chars\":" << source.size()
                  << ",\"source_capacity_bytes\":" << text_bytes(source)
                  << ",\"nodes\":" << doc.nodes.size()
                  << ",\"node_size_bytes\":" << sizeof(cjson5::Node)
                  << ",\"arena_capacity_estimate_bytes\":" << arena
                  << ",\"output_chars\":" << output.size()
                  << ",\"output_capacity_bytes\":" << text_bytes(output) << "}\n";
    }
}
