int SolveQuadraticEquation(float a, float b, float c, float& answer1, float& answer2) const;
float ComputeTimeToCollision(
	const float radius1, const Vector2D& position1, const Vector2D& velocity1,
	const float radius2, const Vector2D& position2, const Vector2D& velocity2) const;
float ComputeTimeToFirstCollision(const float radius, const Vector2D& position, const Vector2D& velocity, 
	const NeighborList& neighbors, bool ignoreCurrentCollisions) const;
