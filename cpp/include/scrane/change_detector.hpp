#pragma once
#include <cstdint>
#include <iosfwd>
#include <vector>
namespace scrane {
struct GrayImage {
    int width{};
    int height{};
    int max_value{255};
    std::vector<std::uint16_t> pixels;
};
GrayImage read_pgm(std::istream& input);
void write_pgm(std::ostream& output, const GrayImage& image);
std::vector<std::uint8_t> detect_change(const GrayImage& before, const GrayImage& after, std::uint16_t threshold);
}
