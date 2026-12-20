package com.expensetracker.dto.telegram;

import jakarta.validation.Valid;
import jakarta.validation.constraints.NotEmpty;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;

import java.util.List;

public record BotExpenseRequest(
        @NotNull Long chatId,
        @NotEmpty @Size(max = 20) List<@Valid BotExpenseItem> expenses) {}
