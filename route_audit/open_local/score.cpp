// Frozen world/agent accessors for the native, unmodified UMANS cost and TTC
// definitions. They expose one snapshot to each candidate and never simulate.
#include <algorithm>
#include <cmath>
#include <iomanip>
#include <iostream>
#include <limits>
#include <string>
#include <utility>
#include <vector>
#include <tools/vector2D.h>

using namespace std;
#if YEAR == 2019
const float MaxFloat = numeric_limits<float>::max();
#endif
struct WorldBase {};
struct Agent;
struct PhantomAgent {
    Vector2D position, velocity;
    const Agent* realAgent;
    float distSqr;
    Vector2D GetPosition() const { return position; }
    Vector2D GetVelocity() const { return velocity; }
    float GetDistanceSquared() const { return distSqr; }
};
#if YEAR == 2019
using LineSegment2D = pair<Vector2D, Vector2D>;
using NeighborList = vector<PhantomAgent>;
#else
using NeighborList = pair<vector<PhantomAgent>, vector<LineSegment2D>>;
#endif

struct Agent {
    Vector2D position, velocity, pref;
    float radius;
    const NeighborList* neighbors;
    const Vector2D& getPosition() const { return position; }
    const Vector2D& getVelocity() const { return velocity; }
    const Vector2D& getPreferredVelocity() const { return pref; }
    const Vector2D& ComputePreferredVelocity() const { return pref; }
    float getRadius() const { return radius; }
    const NeighborList& getNeighbors() const { return *neighbors; }
};

struct CostFunction {
    float range_;
    const NeighborList& GetNeighborsOfAgent(const Agent* a, const WorldBase*) { return *a->neighbors; }
#if YEAR == 2019
    #include "build/declCostFunction2019.inc"
#else
    #include "build/declCostFunction2026.inc"
#endif
};
struct VanToll : CostFunction {
#if YEAR == 2019
    float maxDistance = 5;
    #include "build/declVanToll2019.inc"
#else
    float max_distance = 5;
    #include "build/declVanToll2026.inc"
#endif
};
#if YEAR == 2019
    #include "build/bodies2019.inc"
#else
    #include "build/bodies2026.inc"
#endif

Vector2D readVec() {
    float x, y;
    cin >> x >> y;
    return Vector2D(x, y);
}

int main() {
    VanToll scorer;
    Agent focal;
    focal.position = readVec();
    focal.velocity = readVec();
    focal.pref = readVec();
    cin >> focal.radius >> scorer.range_;
    int count;
    cin >> count;
    vector<Agent> others(count);
    vector<int> ids(count);
    NeighborList neighbors;
    focal.neighbors = &neighbors;
    for (int j = 0; j < count; ++j) {
        cin >> ids[j];
        auto& a = others[j];
        a.position = readVec();
        a.velocity = readVec();
        cin >> a.radius;
        const float ds = (a.position - focal.position).sqrMagnitude();
        PhantomAgent phantom{a.position, a.velocity, &a, ds};
#if YEAR == 2019
        neighbors.push_back(phantom);
#else
        neighbors.first.push_back(phantom);
#endif
    }
    int walls;
    cin >> walls;
    vector<int> wallIds(walls);
    for (int j = 0; j < walls; ++j) {
        cin >> wallIds[j];
        const auto p = readVec(), q = readVec();
#if YEAR != 2019
        neighbors.second.emplace_back(p, q);
#endif
    }
    int candidates;
    cin >> candidates;
    cout << setprecision(10);
    cout << "candidate,ttc,first,detail,distance,collision,angle_adj,abs_speed,angle_old,cost\n";
    for (int i = 0; i < candidates; ++i) {
        int candidate;
        cin >> candidate;
        const auto v = readVec();
        const auto p = focal.position;
        const auto r = focal.radius;
        const float cost = scorer.GetCost(v, &focal, nullptr);
#if YEAR == 2019
        const float ttc = scorer.ComputeTimeToFirstCollision(r, p, v, neighbors, false);
#else
        const float ttc = scorer.ComputeTimeToFirstCollision(p, v, r, neighbors, scorer.range_, false);
#endif
        string first = "none";
        string detail = "-";
        float best = MaxFloat;
        for (int j = 0; j < count; ++j) {
            const auto& a = others[j];
#if YEAR == 2019
            const float t = scorer.ComputeTimeToCollision(r, p, v, a.radius, a.position, a.velocity);
#else
            if (neighbors.first[j].GetDistanceSquared() > scorer.range_ * scorer.range_) continue;
            const float t = scorer.ComputeTimeToCollision(p, v, r, a.position, a.velocity, a.radius);
#endif
            if (t < best) { best = t; first = "agent_" + to_string(ids[j]); }
        }
#if YEAR != 2019
        for (int j = 0; j < walls; ++j) {
            const auto seg = neighbors.second[j];
            if (distanceToLineSquared(p, seg.first, seg.second, true) > scorer.range_ * scorer.range_) continue;
            const float t = scorer.ComputeTimeToCollision_LineSegment(p, v, r, seg);
            if (t < best) {
                best = t;
                first = "wall_" + to_string(wallIds[j]);
                detail = "segment_" + to_string(j);
            }
        }
#endif
        if (best != ttc) return 6;
        const float dist = min(5.0f, ttc == MaxFloat ? ttc : ttc * v.magnitude());
        cout << candidate << ',' << (ttc == MaxFloat ? numeric_limits<float>::infinity() : ttc)
             << ',' << first << ',' << detail << ',' << dist << ',' << 5 - dist
             << ',' << angle(v, focal.pref) << ',' << abs(v.magnitude() - focal.pref.magnitude()) / focal.pref.magnitude()
             << ',' << angle(v, focal.velocity) << ',' << cost << '\n';
    }
    return cin.fail() ? 7 : 0;
}
