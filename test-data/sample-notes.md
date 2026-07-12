# OAuth2 Refresh Token Rotation - Implementation Notes

## BRAIN DUMP - 2024-03-15

Okay so the problem is: our access tokens expire in 15min (good) but users
keep getting logged out b/c the refresh token is a static long-lived token.
If it gets stolen, attacker has access forever. We need ROTATION.

### The Core Idea

```
Client -> Auth Server: here's my refresh_token_v1
Auth Server -> Client: here's new access_token + refresh_token_v2
                       (refresh_token_v1 is now INVALID)
```

If attacker tries to use refresh_token_v1 after legit user already used it:
  - Auth server sees: "wait, v1 was already consumed"
  - ALARM BELLS -> invalidate the ENTIRE token family
  - Both attacker AND legit user get logged out (safe fallback)

### Token Family Concept

```
                    family_id = "fam_abc123"
                         |
           +-------------+-------------+
           |             |             |
        RT_v1         RT_v2         RT_v3
      (consumed)    (consumed)     (active)
```

Each refresh token belongs to a "family" (the original auth grant).
Reuse of any consumed token = compromise detected = nuke the family.

### Database Schema (rough)

```sql
CREATE TABLE refresh_tokens (
    id          UUID PRIMARY KEY,
    family_id   UUID NOT NULL,       -- groups tokens from same auth grant
    user_id     UUID NOT NULL,
    token_hash  VARCHAR(64) NOT NULL, -- SHA-256, never store plaintext!!
    status      ENUM('active', 'consumed', 'revoked'),
    expires_at  TIMESTAMP NOT NULL,
    created_at  TIMESTAMP DEFAULT NOW(),
    consumed_at TIMESTAMP NULL,
    
    -- TODO: add device fingerprint? IP tracking?
    INDEX idx_family (family_id),
    INDEX idx_token_hash (token_hash),
    INDEX idx_user_active (user_id, status)
);
```

### Flow Diagram (ASCII)

```
    +--------+         +---------+         +----------+
    | Client |         | API GW  |         | Auth Svc |
    +---+----+         +----+----+         +----+-----+
        |                   |                   |
        |  GET /api/data    |                   |
        |  [expired AT]     |                   |
        |------------------>|                   |
        |                   |                   |
        |  401 Unauthorized |                   |
        |<------------------|                   |
        |                   |                   |
        | POST /auth/refresh|                   |
        | {refresh_token}   |                   |
        |---------------------------------------->|
        |                   |                   |
        |                   |     validate RT   |
        |                   |     mark consumed |
        |                   |     issue new pair|
        |                   |                   |
        | 200 {new_AT, new_RT}                  |
        |<----------------------------------------|
        |                   |                   |
        |  GET /api/data    |                   |
        |  [new AT]         |                   |
        |------------------>|                   |
        |  200 OK           |                   |
        |<------------------|                   |
```

### Implementation Checklist

- [x] Design token family model
- [x] SHA-256 hash tokens before storage (NEVER plaintext)
- [ ] Implement rotation endpoint `/auth/token/refresh`
- [ ] Add reuse detection logic
  - on token reuse: revoke ALL tokens in family
  - log security event
  - optionally notify user
- [ ] Add cleanup job for expired tokens (cron? or TTL?)
- [ ] Set reasonable expiry: 7 days for RT, 15 min for AT
- [ ] Handle race conditions (two tabs refreshing simultaneously)
  - grace period? 10-second window where old RT still works?
  - or use a mutex/lock per family_id?
- [ ] Add to rate limiter: max 10 refresh attempts per minute per user
- [ ] Integration tests with concurrent refresh scenarios

### Code Snippet - Rotation Logic (Python/FastAPI)

```python
async def rotate_refresh_token(old_token: str, db: AsyncSession) -> TokenPair:
    """Issue a new token pair, invalidating the old refresh token."""
    
    token_hash = sha256(old_token.encode()).hexdigest()
    
    # Find the token
    stmt = select(RefreshToken).where(
        RefreshToken.token_hash == token_hash
    )
    record = (await db.execute(stmt)).scalar_one_or_none()
    
    if not record:
        raise InvalidTokenError("Refresh token not found")
    
    if record.status == "consumed":
        # REUSE DETECTED! Revoke entire family
        await revoke_token_family(record.family_id, db)
        raise TokenReuseDetected(f"Family {record.family_id} compromised")
    
    if record.status == "revoked":
        raise InvalidTokenError("Token has been revoked")
    
    if record.expires_at < datetime.utcnow():
        raise InvalidTokenError("Refresh token expired")
    
    # Mark old token as consumed
    record.status = "consumed"
    record.consumed_at = datetime.utcnow()
    
    # Generate new pair
    new_rt = generate_secure_token()
    new_at = generate_access_token(record.user_id)
    
    # Store new refresh token (same family!)
    new_record = RefreshToken(
        id=uuid4(),
        family_id=record.family_id,  # <-- same family
        user_id=record.user_id,
        token_hash=sha256(new_rt.encode()).hexdigest(),
        status="active",
        expires_at=datetime.utcnow() + timedelta(days=7),
    )
    db.add(new_record)
    await db.commit()
    
    return TokenPair(access_token=new_at, refresh_token=new_rt)
```

### Concerns / Open Questions

1. **Race condition with multiple tabs**: if user has 3 tabs open and AT
   expires in all 3 at same time, all 3 will try to refresh simultaneously.
   Only first one wins, other two trigger reuse detection = user logged out!
   
   Possible solutions:
   - Grace period (10s window after consumption where old RT still works)
   - Client-side: single refresh queue (use BroadcastChannel API)
   - Server-side: optimistic locking with retry
   
2. **Mobile apps**: offline for days, come back, RT expired. UX?
   - Longer RT expiry for mobile? (30 days?)
   - Silent re-auth using device credentials?

3. **Token size**: JWTs can get big. Store RT as opaque string (UUID) 
   and only use JWT for AT?
   - AT = JWT (self-contained, no DB lookup needed)
   - RT = opaque UUID (requires DB lookup, which is fine for refresh)

### Security Considerations

- ALWAYS hash tokens before storage
- Use httpOnly, secure, sameSite=strict cookies for RT
- Bind RT to device fingerprint (optional, adds friction)
- Log all rotation events for audit trail
- Alert on unusual rotation frequency (brute force?)
- Consider certificate-bound tokens (mTLS) for high-sec envs

### References / Reading

- RFC 6749 (OAuth 2.0 Framework)
- RFC 6819 (OAuth 2.0 Threat Model) - section on token replay
- Auth0 blog: "What Are Refresh Token Rotation and Reuse Detection"
- draft-ietf-oauth-security-topics (BCP for OAuth security)

---

## TODO

- [ ] Write ADR for this decision
- [ ] Get security team review
- [ ] Benchmark: how many token lookups/sec can our DB handle?
- [ ] Add Prometheus metrics: rotation_count, reuse_detection_count, family_revocation_count
- [ ] Update API docs with new /auth/refresh endpoint contract
