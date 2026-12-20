package com.expensetracker.dto.telegram;

import jakarta.validation.constraints.NotNull;

public record BotChatRequest(@NotNull Long chatId) {}
