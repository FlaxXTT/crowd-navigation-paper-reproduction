Vector2D ApproximateGlobalMinimumBySampling(Agent* agent, const WorldBase* world,
	const SamplingParameters& params, const CostFunctionList& costFunctions);
int SolveQuadraticEquation(float a, float b, float c, float& answer1, float& answer2) const;
float ComputeTimeToCollision(
	const Vector2D& position1, const Vector2D& velocity1, const float radius1,
	const Vector2D& position2, const Vector2D& velocity2, const float radius2) const;
float ComputeTimeToFirstCollision(const Vector2D& position, const Vector2D& velocity, const float radius,
	const NeighborList& neighbors, bool ignoreCurrentCollisions) const;
float ComputeTimeToCollision_LineSegment(const Vector2D& position, const Vector2D& velocity, const float radius, const LineSegment2D& lineSegment) const;
float ComputeTimeToCollision_LineSegmentInterior(const Vector2D& position, const Vector2D& velocity, const float radius, const LineSegment2D& lineSegment) const;
