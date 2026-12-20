package com.expensetracker.dto.telegram;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;

public record BotLinkRequest(@NotNull Long chatId, @NotBlank @Size(max = 16) String code) {}
