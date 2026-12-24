#include "scrane/change_detector.hpp"

#include <cassert>
#include <cstdint>
#include <sstream>
#include <stdexcept>
#include <vector>

int main() {
    const scrane::GrayImage before{3, 2, 255, {10, 10, 10, 10, 10, 10}};
    const scrane::GrayImage after{3, 2, 255, {10, 11, 80, 10, 200, 10}};
    const auto mask = scrane::detect_change(before, after, 10);
    assert((mask == std::vector<std::uint8_t>{0, 0, 255, 0, 255, 0}));

    std::stringstream portable_ascii("P2\n# reference\n2 2\n15\n0 1 14 15\n");
    const auto parsed = scrane::read_pgm(portable_ascii);
    assert(parsed.width == 2);
    assert(parsed.height == 2);
    assert(parsed.max_value == 15);
    assert((parsed.pixels == std::vector<std::uint16_t>{0, 1, 14, 15}));

    bool rejected = false;
    try {
        const scrane::GrayImage wrong_size{2, 2, 255, {1, 2, 3, 4}};
        (void)scrane::detect_change(before, wrong_size, 0);
    } catch (const std::invalid_argument&) {
        rejected = true;
    }
    assert(rejected);

    std::stringstream sixteen_bit(std::ios::in | std::ios::out | std::ios::binary);
    sixteen_bit << "P5\n2 1\n1023\n";
    sixteen_bit.put(static_cast<char>(0x03));
    sixteen_bit.put(static_cast<char>(0xFF));
    sixteen_bit.put(static_cast<char>(0x00));
    sixteen_bit.put(static_cast<char>(0x01));
    sixteen_bit.seekg(0);
    const auto parsed_sixteen_bit = scrane::read_pgm(sixteen_bit);
    assert((parsed_sixteen_bit.pixels == std::vector<std::uint16_t>{1023, 1}));

    std::stringstream encoded(std::ios::in | std::ios::out | std::ios::binary);
    scrane::write_pgm(encoded, scrane::GrayImage{2, 1, 255, {0, 255}});
    encoded.seekg(0);
    const auto round_trip = scrane::read_pgm(encoded);
    assert((round_trip.pixels == std::vector<std::uint16_t>{0, 255}));
    return 0;
}
