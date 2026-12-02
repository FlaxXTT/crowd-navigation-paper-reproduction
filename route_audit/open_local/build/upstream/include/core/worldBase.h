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
#ifndef LIB_WORLD_BASE_H
#define LIB_WORLD_BASE_H

#include <vector>
#include <memory>
#include <string>

#include "core/agent.h"
#include "core/obstacle.h"

#include "core/AgentKDTree.h"

/*
* Types of world allowed.
*/
enum WorldType { BASE, INFINITE, TORIC };
WorldType StringToWorldType(std::string type);
/*
* Define phantom agents. Neighbor queries should return instances of this struct.
*/
struct PhantomAgent {
	Vector2D position; 
	Vector2D velocity;
	Agent * realAgent; //reference to the corresponding agent (if any)
	PhantomAgent(Vector2D pos, Vector2D vel, Agent * agent = nullptr) : position(pos), velocity(vel), realAgent(agent){}
	PhantomAgent() {}
};
/**
 * Contains the state of the world (agents and obstacles).
 * Defines the scenario (Infinite, toroidal, etc).
 * Updates agent position and manages collisions.
 */
class WorldBase
{
  protected:
	  
	  const WorldType type_;
    //std::vector<Agent*> agents_;
    //std::vector<Obstacle*> obstacles_;

	std::vector<std::unique_ptr<Agent> > agents_;
	std::vector<std::unique_ptr<Obstacle> > obstacles_;

	int iterations_;
	float delta_time_;
    float time_;
	
	AgentKDTree* agentKDTree;

   /**
   * Finds the nearest neighbor of an agent
   * @param position the center of the neighborhood search
   * @param search_radius
   * @param queryingAgent (optional) a pointer to the agent performing the query
   * @returns a pointer to the nearest neighbor of the agent, or a null pointer if none exists
   */
    Agent* findNearestNeighborWithinRadius(const Vector2D& position, float search_radius, const Agent* queryingAgent) const;
	
	/*
	* Neighbor search for an infinite flat world (helper for other neighbor search functions).
	*/
	std::vector<Agent*> getNeighboursFlat(const Vector2D& position, float search_radius, const Agent* queryingAgent) const;

  public :
    WorldBase(WorldType type);

    /**
     * Computes a simple neighbourhood of an agent
     * @param agent_id
     * @returns a vector containing the agents located in the neighbourhood
     */
    std::vector<PhantomAgent> getNeighboursOfAgent(int agent_id, float search_radius) const;

	/*
	* Virtual function. Every world does a different neighbor search.
	*/
	virtual std::vector<PhantomAgent> getNeighbours(Vector2D position, float search_radius, const Agent* queryingAgent) const = 0;

    /**
     * Computes each agent's new velocity and position
     */
    virtual void updateAllAgents();

    /**
     * Updates each agent's position according to their wanted new velocity,
     * managing eventual collisions
     */
    void doStep();

    //void setAgents(const std::vector<Agent *> &agents);
    //void setObstacles(const std::vector<Obstacle *> &obstacles);

	/*
	* Get agent id.
	*/
	Agent* getAgent(int id);
	int getNumAgents();
    std::vector<Agent *> getAgents() const;
    std::vector<Obstacle *> getObstacles() const;
    float getTime() const;

    int getIterations() const;
    float getDeltaTime() const;
    void setDeltaTime(float delta_time);
    void setIterations(int iterations);

	/**
	 * Creates an Agent. Agents should only be created through this function.
	 */
	Agent* createAgent();

	WorldType getType();

	virtual ~WorldBase();

	/*******Nanoflann interface********/
	// Must return the number of data agents
	inline size_t kdtree_get_point_count() const { return agents_.size(); }

	// Returns the dim'th component of the idx'th point in the class:
	// Since this is inlined and the "dim" argument is typically an immediate value, the
	//  "if/else's" are actually solved at compile time.
	inline float kdtree_get_pt(const size_t idx, const size_t dim) const
	{
		if (dim == 0) return agents_[idx]->getPosition().x();
		else return agents_[idx]->getPosition().y();
	}

	// Optional bounding-box computation: return false to default to a standard bbox computation loop.
	//   Return true if the BBOX was already computed by the class and returned in "bb" so it can be avoided to redo it again.
	//   Look at bb.size() to find out the expected dimensionality (e.g. 2 or 3 for point clouds)
	template <class BBOX>
	bool kdtree_get_bbox(BBOX& /* bb */) const { return false; }
	/*******End Nanoflann interface********/
};

#endif //LIB_WORLD_BASE_H
