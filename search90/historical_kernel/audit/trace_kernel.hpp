#pragma once
#include <algorithm>
#include <cmath>
#include <functional>
#include <limits>
#include <stdexcept>
#include <utility>
#include <vector>
#include "upstream/vector2D.h"

namespace native13 {
using namespace std;
constexpr float MaxFloat=numeric_limits<float>::max();
struct WorldBase { float GetDeltaTime()const{return .1f;} };
struct Person {float radius=.25f; float getRadius()const{return radius;}};
struct Neighbor {Vector2D position,velocity; const Person* realAgent;};
using NeighborList=pair<vector<Neighbor>,vector<LineSegment2D>>;
struct Agent {
    Vector2D position,velocity,pref;
    float radius=.25f, nominal=1;
    NeighborList neighbors;
    const Vector2D& getPosition()const{return position;}
    const Vector2D& getVelocity()const{return velocity;}
    const Vector2D& getPreferredVelocity()const{return pref;}
    float getRadius()const{return radius;}
    float getPreferredSpeed()const{return nominal;}
    const NeighborList& getNeighborSubsetInRange(float)const{return neighbors;}
    float getMaximumSpeed()const{throw logic_error("unused sampling radius");}
    float getMaximumAcceleration()const{throw logic_error("unused sampling radius");}
    float ComputeRandomNumber(float,float)const{throw logic_error("not a regular sample");}
};
struct SamplingParameters {
    enum class Base{ZERO,CURRENT_VELOCITY}; Base base=Base::ZERO;
    enum class Radius{PREFERRED_SPEED,MAXIMUM_SPEED,MAXIMUM_ACCELERATION}; Radius radius=Radius::PREFERRED_SPEED;
    enum class BaseDirection{UNIT,CURRENT_VELOCITY,PREFERRED_VELOCITY}; BaseDirection baseDirection=BaseDirection::PREFERRED_VELOCITY;
    enum class Type{RANDOM,REGULAR}; Type type=Type::REGULAR;
    int angle=180,angleSamples=15,speedSamples=2,randomSamples=0;
};
struct CostFunction;
using CostFunctionList=vector<pair<const CostFunction*,float>>;
struct CostFunction {
    float range_=5;
    virtual float GetCost(const Vector2D&,Agent*,const WorldBase*)const=0;
    #include "upstream/declCostFunction.inc"
};
struct VanToll:CostFunction {
    float max_distance=5;
    #include "upstream/declVanToll.inc"
};
#include "upstream/bodies.inc"

inline std::vector<std::array<float,3>> captured;
struct Filter : VanToll {
    function<bool(const Vector2D&)> accepts;
    mutable float best=MaxFloat;
    float GetCost(const Vector2D& v,Agent* a,const WorldBase* w)const override{
        float score=VanToll::GetCost(v,a,w); captured.push_back({v.x(),v.y(),score});
        if(score<best && accepts){
            if(!accepts(v))return MaxFloat;
            best=score;
        }
        return score;
    }
};
} // namespace native13
