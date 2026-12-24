#include "scrane/change_detector.hpp"
#include <cassert>
#include <sstream>
#include <stdexcept>
#include <vector>
int main() {
    std::istringstream before_text("P2\n# reference\n3 2\n255\n10 10 10 10 10 10\n");
    std::istringstream after_text("P2\n3 2\n255\n10 11 80 10 200 10\n");
    const auto before = scrane::read_pgm(before_text);
    const auto after = scrane::read_pgm(after_text);
    const auto mask = scrane::detect_change(before, after, 10);
    assert((mask == std::vector<std::uint8_t>{0, 0, 255, 0, 255, 0}));
    bool rejected = false;
    try {
        auto different = after;
        different.width = 2;
        (void)scrane::detect_change(before, different, 1);
    } catch (const std::invalid_argument&) { rejected = true; }
    assert(rejected);
    std::ostringstream output;
    scrane::GrayImage mask_image{before.width, before.height, 255, {}};
    mask_image.pixels.assign(mask.begin(), mask.end());
    scrane::write_pgm(output, mask_image);
    assert(output.str().find("P2") == 0);
    return 0;
}
