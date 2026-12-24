#include "scrane/change_detector.hpp"

#include <fstream>
#include <iostream>
#include <stdexcept>
#include <string>

namespace {
int parse_threshold(const char* value, int maximum) {
    std::size_t parsed = 0;
    int threshold = 0;
    try {
        threshold = std::stoi(value, &parsed);
    } catch (const std::exception&) {
        throw std::invalid_argument("Threshold must be an integer");
    }
    if (parsed != std::string(value).size() || threshold < 0 || threshold > maximum) {
        throw std::invalid_argument("Threshold must be between 0 and the image maximum value");
    }
    return threshold;
}
}

int main(int argc, char* argv[]) {
    if (argc < 4 || argc > 5) {
        std::cerr << "Usage: scrane-native BEFORE.pgm AFTER.pgm OUTPUT.pgm [THRESHOLD]\n";
        return 2;
    }
    try {
        std::ifstream before_file(argv[1], std::ios::binary);
        std::ifstream after_file(argv[2], std::ios::binary);
        if (!before_file) {
            throw std::runtime_error("Cannot open reference image: " + std::string(argv[1]));
        }
        if (!after_file) {
            throw std::runtime_error("Cannot open comparison image: " + std::string(argv[2]));
        }
        const auto before = scrane::read_pgm(before_file);
        const auto after = scrane::read_pgm(after_file);
        const int threshold = argc == 5 ? parse_threshold(argv[4], before.max_value) : 0;
        const auto mask = scrane::detect_change(before, after, static_cast<std::uint16_t>(threshold));
        scrane::GrayImage output{before.width, before.height, 255, {}};
        output.pixels.reserve(mask.size());
        for (const auto value : mask) {
            output.pixels.push_back(value);
        }
        std::ofstream output_file(argv[3], std::ios::binary);
        if (!output_file) {
            throw std::runtime_error("Cannot create output image: " + std::string(argv[3]));
        }
        scrane::write_pgm(output_file, output);
        std::size_t changed = 0;
        for (const auto value : mask) {
            changed += value == 255U ? 1U : 0U;
        }
        std::cout << "SCRANE native analysis complete: " << changed
                  << " changed pixels across " << mask.size() << " valid pixels.\n";
        return 0;
    } catch (const std::exception& error) {
        std::cerr << "SCRANE native error: " << error.what() << '\n';
        return 2;
    }
}
