#include "scrane/change_detector.hpp"
#include <cctype>
#include <istream>
#include <limits>
#include <ostream>
#include <stdexcept>
#include <string>

namespace scrane {
namespace {
std::string next_token(std::istream& input) {
    std::string value;
    char ch{};
    while (input.get(ch)) {
        if (ch == '#') { input.ignore(std::numeric_limits<std::streamsize>::max(), '\n'); continue; }
        if (!std::isspace(static_cast<unsigned char>(ch))) { value.push_back(ch); break; }
    }
    while (input.get(ch)) {
        if (ch == '#') { input.ignore(std::numeric_limits<std::streamsize>::max(), '\n'); break; }
        if (std::isspace(static_cast<unsigned char>(ch))) break;
        value.push_back(ch);
    }
    if (value.empty()) throw std::runtime_error("Truncated PGM file");
    return value;
}
int parse_int(const std::string& text, const char* field, bool allow_zero = false) {
    std::size_t used = 0;
    int value = 0;
    try { value = std::stoi(text, &used); }
    catch (const std::exception&) { throw std::runtime_error(std::string("Invalid PGM ") + field); }
    if (used != text.size() || value < (allow_zero ? 0 : 1))
        throw std::runtime_error(std::string("Invalid PGM ") + field);
    return value;
}
void validate(const GrayImage& image) {
    if (image.width <= 0 || image.height <= 0 || image.max_value <= 0 || image.max_value > 65535)
        throw std::invalid_argument("PGM dimensions or maximum value are invalid");
    const auto count = static_cast<std::size_t>(image.width) * static_cast<std::size_t>(image.height);
    if (count > 25000000U || image.pixels.size() != count)
        throw std::invalid_argument("PGM pixel count is invalid or exceeds the safety limit");
    for (auto value : image.pixels)
        if (value > image.max_value) throw std::invalid_argument("PGM pixel exceeds declared maximum");
}
}
GrayImage read_pgm(std::istream& input) {
    if (next_token(input) != "P2") throw std::runtime_error("Native kernel supports ASCII P2 PGM only");
    GrayImage image;
    image.width = parse_int(next_token(input), "width");
    image.height = parse_int(next_token(input), "height");
    image.max_value = parse_int(next_token(input), "maximum value");
    if (image.max_value > 65535) throw std::runtime_error("PGM maximum value exceeds 65535");
    const auto count = static_cast<std::size_t>(image.width) * static_cast<std::size_t>(image.height);
    if (count > 25000000U) throw std::runtime_error("PGM image exceeds native pixel limit");
    image.pixels.reserve(count);
    for (std::size_t i = 0; i < count; ++i) {
        const auto pixel = parse_int(next_token(input), "pixel", true);
        if (pixel > image.max_value) throw std::runtime_error("PGM pixel exceeds declared maximum");
        image.pixels.push_back(static_cast<std::uint16_t>(pixel));
    }
    validate(image);
    return image;
}
void write_pgm(std::ostream& output, const GrayImage& image) {
    validate(image);
    output << "P2\n" << image.width << ' ' << image.height << "\n255\n";
    for (std::size_t i = 0; i < image.pixels.size(); ++i) {
        const auto scaled = static_cast<unsigned int>(image.pixels[i]) * 255U / static_cast<unsigned int>(image.max_value);
        output << scaled << (i % static_cast<std::size_t>(image.width) + 1U == static_cast<std::size_t>(image.width) ? '\n' : ' ');
    }
    if (!output) throw std::runtime_error("Could not write PGM output");
}
std::vector<std::uint8_t> detect_change(const GrayImage& before, const GrayImage& after, std::uint16_t threshold) {
    validate(before);
    validate(after);
    if (before.width != after.width || before.height != after.height || before.max_value != after.max_value)
        throw std::invalid_argument("Before and after PGM images must share dimensions and maximum value");
    if (threshold > before.max_value) throw std::invalid_argument("Threshold exceeds image maximum value");
    std::vector<std::uint8_t> mask(before.pixels.size(), 0);
    for (std::size_t i = 0; i < mask.size(); ++i) {
        const int delta = static_cast<int>(after.pixels[i]) - static_cast<int>(before.pixels[i]);
        const auto magnitude = static_cast<unsigned int>(delta < 0 ? -delta : delta);
        mask[i] = magnitude > threshold ? 255U : 0U;
    }
    return mask;
}
}
