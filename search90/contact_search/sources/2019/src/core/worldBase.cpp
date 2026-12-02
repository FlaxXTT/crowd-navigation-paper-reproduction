/* Crowd Simulator Engine
** Copyright(C) 2018 - Inria Rennes - Rainbow - Julien Pettre
**
** This program is free software; you can redistribute it and/or
** modify it under the terms of the GNU General Public License
** as published by the Free Software Foundation; either version 3
** of the License, or (at your option) any later version.
**
** This program is distributed in the hope that it will be useful,
** but WITHOUT ANY WARRANTY; without even the implied warranty of
** MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.See the
** GNU General Public License for more details.
**
** You should have received a copy of the GNU General Public License
** along with this program.If not, see < https://www.gnu.org/licenses/>.
**
** Authors: Axel Lopez Gandia, Javad Amirian, Florian Berton,
**	Julien Legros, Lucas Pelerin, Beatriz Cabrero Daniel, Fabien Grzeskowiak,
**	Alicia Nicás Miquel, Alexandre Bonneau, Wouter Van toll, Benjamin Niay.
**
**	Contact : crowd_group@inria.fr
*/

#include <core/worldBase.h>

using namespace nanoflann;
using namespace std;

WorldType StringToWorldType(std::string type) {
	if (type == "Infinite") {
		return WorldType::INFINITE;
	}
	else if (type == "Toric") {
		return WorldType::TORIC;
	}
	else {
		return WorldType::BASE;
	}
}

WorldBase::WorldBase(WorldType type) : type_(type)
{
	time_ = 0;
	agentKDTree = nullptr;
}

std::vector<PhantomAgent> WorldBase::getNeighboursOfAgent(int agent_id, float search_radius) const
{
	return getNeighbours(agents_[agent_id]->getPosition(), search_radius, agents_[agent_id].get());
}

std::vector<Agent*> WorldBase::getNeighboursFlat(const Vector2D& position, float search_radius, const Agent* queryingAgent) const
{
	// get the IDs of neighbors
	const auto& agentIDs = agentKDTree->FindAllAgentsInRange(position, search_radius, queryingAgent);

	// convert them to agent pointers
	std::vector<Agent*> result;
	for (const auto& ID : agentIDs)
		result.push_back(agents_[ID].get());

	return result;
}

// Find the nearest neighbor of an agent within a radius
Agent* WorldBase::findNearestNeighborWithinRadius(const Vector2D& position, float search_radius, const Agent* queryingAgent) const
{
	// get the ID of the nearest neighbor
	const auto& agentIDs = agentKDTree->FindKNearestAgents(position, 1, queryingAgent);

	if (agentIDs.empty())
		return nullptr;

	// the list should contain 1 result; convert that ID to an agent pointer
	return agents_[agentIDs[0]].get();
}

void WorldBase::doStep()
{
	time_ += delta_time_;
	
	// 1. build the KD tree for nearest-neighbor computations
	if (agentKDTree != nullptr)
		delete agentKDTree;
	agentKDTree = new AgentKDTree(agents_);

	// 2. perform local navigation for each agent, to compute a new velocity for them
#pragma omp parallel for
	for (int i = 0; i < (int)agents_.size(); ++i)
		agents_[i]->runPolicy(this);

	// 3. move all agents to their new positions
	updateAllAgents();
}

void WorldBase::updateAllAgents()
{
#pragma omp parallel for
	for (int i = 0; i < (int)agents_.size(); i++)
	{
		Agent* agent = agents_[i].get();
		agent->setVelocity(agent->getNextVelocity());
		agent->setPosition(agent->getPosition() + agent->getVelocity() * delta_time_);
	}
}

std::vector<Agent *> WorldBase::getAgents() const
{
	std::vector<Agent*> agents;
	for (auto & agent : agents_)
		agents.push_back(agent.get());

    return agents;
}

std::vector<Obstacle *> WorldBase::getObstacles() const
{
    return std::vector<Obstacle *>();
}

float WorldBase::getTime() const
{
    return time_;
}

float WorldBase::getDeltaTime() const
{
  return delta_time_;
}

void WorldBase::setDeltaTime(float delta_time)
{
  delta_time_ = delta_time;
}

void WorldBase::setIterations(int iterations)
{
  iterations_ = iterations;
}

int WorldBase::getIterations() const
{
  return iterations_;
}

Agent* WorldBase::createAgent() {
	agents_.push_back(std::make_unique<Agent>());
	Agent* agent = agents_.back().get();
	agent->setID((int)agents_.size() - 1);
	return agent;
}

Agent* WorldBase::getAgent(int id) {
	return agents_[id].get();
}
int WorldBase::getNumAgents() {
	return (int)agents_.size();
}

WorldType WorldBase::getType() {
	return type_;
}

WorldBase::~WorldBase()
{
	if (agentKDTree != nullptr)
		delete agentKDTree;
}