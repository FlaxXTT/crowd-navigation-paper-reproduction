int CostFunction::SolveQuadraticEquation(float a, float b, float c, float& answer1, float& answer2) const
{
	const float D = b * b - 4 * a*c;
	if (D < 0)
		return 0;
	if (D == 0)
	{
		answer1 = -b / 2 * a;
		return 1;
	}
	else
	{
		const float minusBdiv2A = -b / (2 * a);
		const float sqrtDdiv2A = sqrt(D) / (2 * a);
		answer1 = minusBdiv2A + sqrtDdiv2A;
		answer2 = minusBdiv2A - sqrtDdiv2A;
		return 2;
	}
}

float CostFunction::ComputeTimeToCollision(
	const float radius1, const Vector2D& position1, const Vector2D& velocity1,
	const float radius2, const Vector2D& position2, const Vector2D& velocity2) const
{
	const Vector2D PDiff(position1 - position2);
	const float Radii = radius1 + radius2;
	const float RadiiSq = Radii * Radii;

	// is there already a collision now?
	if (PDiff.sqrMagnitude() <= RadiiSq)
		return 0;
	
	const Vector2D VDiff(velocity1 - velocity2);

	// To find out at what time the two moving disks first intersect, we must solve the following equation:
	//      dist(p1 + v1*t, p2 + v2*t) = r1 + r2
	// =>   || PDiff + VDiff*t || = Radii
	// =>   || PDiff + VDiff*t ||^2 = Radii^2
	// =>   V.x^2*t^2 + 2*P.x*V.x*t + P.x^2 + (same for .y) = R^2
	// =>   (V.x*V.x + V.y*V.y) * t^2 + 2*(P.x*V.x + P.y*V.y) * t + (P.x*P.x + P.y*P.y) = R^2
	// =>   (V.V)*t^2 + 2*(P.)*t + (P.P) = R^2
	const float a = VDiff.dot(VDiff);
	const float b = 2 * PDiff.dot(VDiff);
	const float c = PDiff.dot(PDiff) - RadiiSq;

	float t1 = MaxFloat, t2 = MaxFloat;
	const int nrSolutions = SolveQuadraticEquation(a, b, c, t1, t2);

	// ignore solutions that lie in the past
	if (t1 < 0) t1 = MaxFloat;
	if (t2 < 0) t2 = MaxFloat;

	// choose the solution that occurs first; could be MaxDouble if there are no solutions
	return std::min(t1, t2);
}

float CostFunction::ComputeTimeToFirstCollision(const float radius, const Vector2D& position, const Vector2D& velocity, 
	const NeighborList& neighbors, bool ignoreCurrentCollisions) const
{
	float minTTC = MaxFloat;

	for (const auto& neighbor : neighbors)
	{
		float ttc = ComputeTimeToCollision(radius, position, velocity, neighbor.realAgent->getRadius(), neighbor.position, neighbor.velocity);
		
		// ignore current collisions?
		if (ignoreCurrentCollisions && ttc == 0)
			continue;

		if (ttc < minTTC)
			minTTC = ttc;
	}

	return minTTC;
}

float VanToll::GetCost(const Vector2D& velocity, const Agent* agent, const WorldBase * world)
{
	const Vector2D& currentPos = agent->getPosition();
	const Vector2D& currentVel = agent->getVelocity();
	const Vector2D& prefVel = agent->ComputePreferredVelocity();
	const float prefSpeed = prefVel.magnitude();
	const float speed = velocity.magnitude();

	// compute the time to collision
	const float candidateTTC = ComputeTimeToFirstCollision(agent->getRadius(), currentPos, velocity, GetNeighborsOfAgent(agent, world), false);

	// compute the distance to collision, bounded by the viewing distance
	float distanceToCollision = (candidateTTC == MaxFloat ? MaxFloat : candidateTTC * speed);
	if (distanceToCollision > maxDistance)
		distanceToCollision = maxDistance;

	const float distanceToCollisionFrac = (maxDistance - distanceToCollision) / maxDistance;

	const float deviationFromPreferredAngle = angle(velocity, prefVel);
	const float deviationFromPreferredSpeed = abs(speed - prefSpeed) / prefSpeed;
	const float deviationFromCurrentAngle = angle(velocity, currentVel);

	// The cost of this velocity is a weighted sum of various factors
	const float Weight_DistanceToCollision = 1;
	const float Weight_DeviationFromPreferredAngle = 1;
	const float Weight_DeviationFromPreferredSpeed = 1;
	const float Weight_DeviationFromCurrentAngle = 1;

	const float candidateCost =
		Weight_DistanceToCollision * (maxDistance - distanceToCollision) +
		Weight_DeviationFromPreferredAngle * deviationFromPreferredAngle +
		Weight_DeviationFromPreferredSpeed * deviationFromPreferredSpeed +
		Weight_DeviationFromCurrentAngle * deviationFromCurrentAngle;

	return candidateCost;
}
