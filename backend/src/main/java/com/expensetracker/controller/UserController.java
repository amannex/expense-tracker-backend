package com.expensetracker.controller;

import com.expensetracker.dto.PreferencesDto;
import com.expensetracker.model.User;
import com.expensetracker.service.UserService;
import jakarta.validation.Valid;
import lombok.RequiredArgsConstructor;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.*;

/** Per-account settings for the signed-in user. Requires a valid JWT like every non-auth route. */
@RestController
@RequestMapping("/users/me/preferences")
@RequiredArgsConstructor
public class UserController {

    private final UserService userService;

    @GetMapping
    public ResponseEntity<PreferencesDto> getPreferences(Authentication authentication) {
        User user = userService.findByUsername(authentication.getName());
        return ResponseEntity.ok(new PreferencesDto(user.getCurrency()));
    }

    @PutMapping
    public ResponseEntity<PreferencesDto> updatePreferences(@Valid @RequestBody PreferencesDto request,
                                                            Authentication authentication) {
        User user = userService.updateCurrency(authentication.getName(), request.getCurrency());
        return ResponseEntity.ok(new PreferencesDto(user.getCurrency()));
    }
}
