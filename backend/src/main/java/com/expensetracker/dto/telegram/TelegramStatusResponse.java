package com.expensetracker.dto.telegram;

import java.time.Instant;

public record TelegramStatusResponse(boolean linked, Instant linkedAt) {}
