#include "model.hpp"
#include <iostream>
#include <stdexcept>

void require(bool pass, const char* message) {
    if (!pass) throw std::runtime_error(message);
}

int main() {
    constexpr double alpha = 0.1/0.25;
    Agent moving;
    moving.dir = {1,0};
    moving.view_velocity = {1,0};
    Vec previous_dir = moving.dir;
    Vec expected_v = {1,0};
    for (int frame=1; frame<=12; ++frame) {
        const Vec target = {-1,0};
        expected_v = expected_v + (target-expected_v)*alpha;
        update_view(moving,target,alpha);
        previous_dir = unit(previous_dir+(unit(target)-previous_dir)*alpha);
        require(norm(moving.view_velocity-expected_v)<1e-12,"relaxation mismatch");
        require(moving.dir.x==(frame==1?1:-1),"reversal response incorrect");
        require(previous_dir.x==1,"legacy counterexample not reproduced");
    }

    Agent rest;
    rest.dir={0,1};
    update_view(rest,{},alpha);
    require(rest.dir.y==1 && norm2(rest.view_velocity)==0,"stationary heading lost");
    rest.v={10,0}; // A contact impulse can change physical v without selecting a new direction.
    update_view(rest,{0,1},alpha);
    require(rest.dir.y==1 && rest.view_velocity.x==0,"contact changed intended direction");

    World room;
    room.rings={{{-5,-5},{-5,5},{5,5},{5,-5}}};
    for(size_t i=0;i<4;++i) room.edges.push_back({room.rings[0][i],room.rings[0][(i+1)%4],0});
    std::vector<Agent> crowd(3);
    crowd[0]=moving; crowd[1].p={-2,0};crowd[2].p={2,0};
    index_agents(crowd);
    require(perceive(room,crowd,0).agents==std::vector<int>{1},"FOV did not turn west");
    crowd[0].dir=previous_dir;
    index_agents(crowd);
    require(perceive(room,crowd,0).agents==std::vector<int>{2},"legacy FOV counterexample failed");
    std::cout<<"PASS: reversal, relaxation, rest, push independence, actual neighbor FOV.\n";
}
