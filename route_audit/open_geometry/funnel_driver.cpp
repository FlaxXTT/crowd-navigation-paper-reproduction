#include <cmath>
#include <iomanip>
#include <iostream>
#include <limits>
#include <vector>

#include "corridormap/runtime.h"

// Adapter for the polygonal (portal-only) overload. No native disk corridor
// is reconstructed. The upstream routine only reads the two portal arrays,
// their count and a positive disk count as an entry assertion.
int main() {
    int count;
    corridormap::Vec2 start{}, goal{};
    if (!(std::cin >> count >> start.x >> start.y >> goal.x >> goal.y) || count < 0)
        return 1;
    std::vector<corridormap::Vec2> left(count + 1), right(count + 1);
    for (int i = 0; i < count; ++i)
        if (!(std::cin >> left[i].x >> left[i].y >> right[i].x >> right[i].y))
            return 1;
    // Upstream substitutes the target for last_portal, so allocate a final
    // target sentinel after *all* the actual inter-cell portals.
    left.back() = right.back() = goal;
    corridormap::Corridor corridor{};
    corridor.num_disks = 1;
    corridor.max_portals = corridor.num_portals = count + 1;
    corridor.portal_l = left.data();
    corridor.portal_r = right.data();
    std::vector<corridormap::Vec2> out(2 * count + 10);
    const auto written = corridormap::find_shortest_path(
        corridor, start, goal, 0, count, out.data(), static_cast<int>(out.size()));
    if (written == static_cast<int>(out.size()) || written < 2) return 2;
    std::cout << std::setprecision(std::numeric_limits<float>::max_digits10);
    for (int i = 0; i < written; ++i)
        std::cout << out[i].x << ' ' << out[i].y << '\n';
}
