#include "scrane/change_detector.hpp"

#include <algorithm>
#include <cctype>
#include <cstdlib>
#include <istream>
#include <limits>
#include <ostream>
#include <stdexcept>
#include <string>

namespace scrane {
namespace {

std::string read_token(std::istream& input) {
    while (true) {
        const int next = input.peek();
        if (next == std::char_traits<char>::eof()) {
            throw std::runtime_error("Unexpected end of PGM header");
        }
        if (std::isspace(static_cast<unsigned char>(next)) != 0) {
            input.get();
            continue;
        }
        if (next == '#') {
            input.ignore(std::numeric_limits<std::streamsize>::max(), '\n');
            continue;
        }
        break;
    }
    std::string token;
    while (true) {
        const int next = input.peek();
        if (next == std::char_traits<char>::eof()
            || std::isspace(static_cast<unsigned char>(next)) != 0
            || next == '#') {
            break;
        }
        token.push_back(static_cast<char>(input.get()));
    }
    if (token.empty()) {
        throw std::runtime_error("Invalid empty token in PGM header");
    }
    return token;
}

int parse_integer(const std::string& token, const char* name, bool allow_zero = false) {
    std::size_t parsed = 0;
    int value = 0;
    try {
        value = std::stoi(token, &parsed);
    } catch (const std::exception&) {
        throw std::runtime_error(std::string("Invalid PGM ") + name);
    }
    if (parsed != token.size() || value < 0 || (!allow_zero && value == 0)) {
        throw std::runtime_error(std::string("Invalid PGM ") + name);
    }
    return value;
}

void validate_image(const GrayImage& image) {
    if (image.width <= 0 || image.height <= 0 || image.max_value <= 0 || image.max_value > 65535) {
        throw std::invalid_argument("Image dimensions and maximum value are invalid");
    }
    const auto expected = static_cast<std::size_t>(image.width)
        * static_cast<std::size_t>(image.height);
    if (expected > 25'000'000U || image.pixels.size() != expected) {
        throw std::invalid_argument("Image pixel count is invalid or exceeds the native safety limit");
    }
    if (std::any_of(image.pixels.begin(), image.pixels.end(), [&image](std::uint16_t value) {
            return value > image.max_value;
        })) {
        throw std::invalid_argument("Image contains a pixel above its declared maximum value");
    }
}

}  // namespace

GrayImage read_pgm(std::istream& input) {
    const std::string magic = read_token(input);
    if (magic != "P2" && magic != "P5") {
        throw std::runtime_error("Only P2 and P5 grayscale PGM files are supported by the native kernel");
    }
    GrayImage image;
    image.width = parse_integer(read_token(input), "width");
    image.height = parse_integer(read_token(input), "height");
    image.max_value = parse_integer(read_token(input), "maximum value");
    if (image.max_value > 65535) {
        throw std::runtime_error("PGM maximum value cannot exceed 65535");
    }
    const auto count = static_cast<std::size_t>(image.width)
        * static_cast<std::size_t>(image.height);
    if (count > 25'000'000U) {
        throw std::runtime_error("PGM raster exceeds the native pixel limit");
    }
    image.pixels.resize(count);

    if (magic == "P2") {
        for (auto& pixel : image.pixels) {
            const auto value = parse_integer(read_token(input), "pixel value", true);
            if (value > image.max_value) {
                throw std::runtime_error("PGM pixel exceeds its declared maximum value");
            }
            pixel = static_cast<std::uint16_t>(value);
        }
    } else {
        const int separator = input.get();
        if (separator == std::char_traits<char>::eof()
            || std::isspace(static_cast<unsigned char>(separator)) == 0) {
            throw std::runtime_error("PGM binary header is missing its data separator");
        }
        if (separator == '\r' && input.peek() == '\n') {
            input.get();
        }
        if (image.max_value < 256) {
            std::vector<char> bytes(count);
            input.read(bytes.data(), static_cast<std::streamsize>(bytes.size()));
            if (input.gcount() != static_cast<std::streamsize>(bytes.size())) {
                throw std::runtime_error("PGM binary pixel data is truncated");
            }
            std::transform(bytes.begin(), bytes.end(), image.pixels.begin(), [](char value) {
                return static_cast<std::uint16_t>(static_cast<unsigned char>(value));
            });
        } else {
            for (auto& pixel : image.pixels) {
                const int high = input.get();
                const int low = input.get();
                if (high == std::char_traits<char>::eof() || low == std::char_traits<char>::eof()) {
                    throw std::runtime_error("PGM 16-bit pixel data is truncated");
                }
                pixel = static_cast<std::uint16_t>((high << 8) | low);
            }
        }
    }
    validate_image(image);
    return image;
}

void write_pgm(std::ostream& output, const GrayImage& image) {
    validate_image(image);
    output << "P5\n" << image.width << ' ' << image.height << "\n255\n";
    for (const auto pixel : image.pixels) {
        const auto scaled = static_cast<std::uint8_t>(
            (static_cast<unsigned int>(pixel) * 255U) / static_cast<unsigned int>(image.max_value)
        );
        output.put(static_cast<char>(scaled));
    }
    if (!output) {
        throw std::runtime_error("Could not write PGM output");
    }
}

std::vector<std::uint8_t> detect_change(
    const GrayImage& before,
    const GrayImage& after,
    std::uint16_t threshold
) {
    validate_image(before);
    validate_image(after);
    if (before.width != after.width || before.height != after.height) {
        throw std::invalid_argument("Before and after PGM images must have identical dimensions");
    }
    if (before.max_value != after.max_value) {
        throw std::invalid_argument("Before and after PGM images must use the same maximum value");
    }
    if (threshold > before.max_value) {
        throw std::invalid_argument("Threshold cannot exceed the image maximum value");
    }
    std::vector<std::uint8_t> mask(before.pixels.size(), 0U);
    for (std::size_t index = 0; index < before.pixels.size(); ++index) {
        const auto left = static_cast<int>(before.pixels[index]);
        const auto right = static_cast<int>(after.pixels[index]);
        const auto difference = static_cast<unsigned int>(std::abs(right - left));
        mask[index] = difference > threshold ? 255U : 0U;
    }
    return mask;
}

}  // namespace scrane
