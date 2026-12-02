#pragma once
#include <cmath>
#include <limits>

// First entry of a constant-velocity ray into a closed goal disk.
inline double goal_entry_time(double dx,double dy,double vx,double vy,double radius){
    const double c=dx*dx+dy*dy-radius*radius;
    if(c<=0)return 0;
    const double a=vx*vx+vy*vy;
    const double toward=dx*vx+dy*vy;
    if(a==0 || toward<=0)return std::numeric_limits<double>::infinity();
    const double disc=toward*toward-a*c;
    if(disc<0)return std::numeric_limits<double>::infinity();
    return c/(toward+std::sqrt(disc));
}
