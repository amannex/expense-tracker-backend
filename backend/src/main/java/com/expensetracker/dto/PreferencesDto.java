package com.expensetracker.dto;

import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Pattern;
import lombok.AllArgsConstructor;
import lombok.Data;
import lombok.NoArgsConstructor;

@Data
@NoArgsConstructor
@AllArgsConstructor
public class PreferencesDto {
    /** Display currency. Must match one of the codes the frontend offers. */
    @NotNull
    @Pattern(regexp = "USD|EUR|GBP|INR|CAD|AUD|JPY", message = "Unsupported currency")
    private String currency;
}
