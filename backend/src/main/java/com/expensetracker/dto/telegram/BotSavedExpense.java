package com.expensetracker.dto.telegram;

import java.math.BigDecimal;
import java.time.LocalDate;

public record BotSavedExpense(Long id, String category, BigDecimal amount, String description, LocalDate date) {}
