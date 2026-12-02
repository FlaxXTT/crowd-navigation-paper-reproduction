#include "build/disk_sight/planning.cpp"
#include <iostream>
#include <stdexcept>

int main() {
    World world;
    world.edges={{{0,0},{0,3},0}};
    Vec eye{-2,-.1}, goal{3,-.1};
    double physical=first_hidden(world,eye,eye,goal);
    double disk=disk_hidden(world,eye,eye,goal);
    double expected=(-std::sqrt(.25*.25-.1*.1)-eye.x)/5.;
    if(physical!=1. || std::abs(disk-expected)*5>.0015)
        throw std::runtime_error("grazing corner check failed");
    if(disk_hidden(world,{-2,-1},{-2,-1},{3,-1})!=1.)
        throw std::runtime_error("clear ray check failed");
    if(disk_hidden(world,{0,-.1},{0,-.1},{0,-1})!=1.)
        throw std::runtime_error("overlap recovery check failed");
    std::cout<<"point_ray_fraction="<<physical<<"\ndisk_ray_fraction="<<disk
             <<"\nanalytic_disk_fraction="<<expected<<"\nclear_and_recovery=passed\n";
}
