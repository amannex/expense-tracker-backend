package com.expensetracker.dto.telegram;

import java.time.Instant;

public record LinkCodeResponse(String code, Instant expiresAt) {}
