#include "scrane/change_detector.hpp"
#include <fstream>
#include <iostream>
#include <stdexcept>
#include <string>
int main(int argc, char* argv[]) {
    if (argc < 4 || argc > 5) {
        std::cerr << "Usage: scrane-native BEFORE.pgm AFTER.pgm OUTPUT.pgm [threshold]\n";
        return 2;
    }
    try {
        const auto raw = argc == 5 ? std::stoul(argv[4]) : 0UL;
        if (raw > 65535UL) throw std::invalid_argument("Threshold must be between 0 and 65535");
        std::ifstream before_file(argv[1]), after_file(argv[2]);
        if (!before_file || !after_file) throw std::runtime_error("Could not open an input PGM file");
        const auto before = scrane::read_pgm(before_file);
        const auto after = scrane::read_pgm(after_file);
        const auto mask = scrane::detect_change(before, after, static_cast<std::uint16_t>(raw));
        scrane::GrayImage output{before.width, before.height, 255, {}};
        output.pixels.assign(mask.begin(), mask.end());
        std::ofstream output_file(argv[3]);
        if (!output_file) throw std::runtime_error("Could not open output path");
        scrane::write_pgm(output_file, output);
        std::size_t changed = 0;
        for (auto value : mask) if (value != 0) ++changed;
        std::cout << "Changed pixels: " << changed << " / " << mask.size() << '\n';
        return 0;
    } catch (const std::exception& error) {
        std::cerr << "SCRANE native: " << error.what() << '\n';
        return 2;
    }
}
