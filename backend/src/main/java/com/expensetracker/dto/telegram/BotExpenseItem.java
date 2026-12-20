package com.expensetracker.dto.telegram;

import jakarta.validation.constraints.DecimalMax;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Positive;
import jakarta.validation.constraints.Size;

import java.math.BigDecimal;
import java.time.LocalDate;

public record BotExpenseItem(
        @NotBlank @Size(max = 50) String category,
        @NotNull @Positive @DecimalMax("10000000") BigDecimal amount,
        @NotBlank @Size(max = 255) String description,
        @NotNull LocalDate date) {}
