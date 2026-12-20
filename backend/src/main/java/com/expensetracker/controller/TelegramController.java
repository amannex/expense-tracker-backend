package com.expensetracker.controller;

import com.expensetracker.dto.telegram.LinkCodeResponse;
import com.expensetracker.dto.telegram.TelegramStatusResponse;
import com.expensetracker.service.TelegramLinkService;
import lombok.RequiredArgsConstructor;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.*;

/** Endpoints the logged-in web app uses (JWT required) to connect Telegram. */
@RestController
@RequestMapping("/telegram")
@RequiredArgsConstructor
public class TelegramController {

    private final TelegramLinkService telegramLinkService;

    @PostMapping("/link-code")
    public ResponseEntity<LinkCodeResponse> createLinkCode(Authentication authentication) {
        return ResponseEntity.ok(telegramLinkService.createLinkCode(authentication.getName()));
    }

    @GetMapping("/status")
    public ResponseEntity<TelegramStatusResponse> status(Authentication authentication) {
        return ResponseEntity.ok(telegramLinkService.status(authentication.getName()));
    }

    @DeleteMapping("/link")
    public ResponseEntity<Void> unlink(Authentication authentication) {
        telegramLinkService.unlinkUser(authentication.getName());
        return ResponseEntity.noContent().build();
    }
}
