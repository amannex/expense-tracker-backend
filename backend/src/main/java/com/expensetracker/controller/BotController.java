package com.expensetracker.controller;

import com.expensetracker.dto.telegram.BotChatRequest;
import com.expensetracker.dto.telegram.BotExpenseRequest;
import com.expensetracker.dto.telegram.BotLinkRequest;
import com.expensetracker.dto.telegram.BotLinkResponse;
import com.expensetracker.dto.telegram.BotSavedExpense;
import com.expensetracker.exception.BotAuthException;
import com.expensetracker.service.TelegramLinkService;
import jakarta.validation.Valid;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.List;
import java.util.Map;

/**
 * Server-to-server endpoints for the Telegram bot service. They carry no user
 * JWT; the bot proves itself with the shared BOT_API_SECRET header, and every
 * call is scoped to the user linked to the given chat id.
 */
@RestController
@RequestMapping("/bot")
public class BotController {

    static final String SECRET_HEADER = "X-Bot-Secret";

    private final TelegramLinkService telegramLinkService;
    private final byte[] botSecret;

    public BotController(TelegramLinkService telegramLinkService,
                         @Value("${app.bot-api-secret:}") String botSecret) {
        this.telegramLinkService = telegramLinkService;
        this.botSecret = botSecret.getBytes(StandardCharsets.UTF_8);
    }

    @PostMapping("/link")
    public ResponseEntity<BotLinkResponse> link(@RequestHeader(value = SECRET_HEADER, required = false) String secret,
                                                @Valid @RequestBody BotLinkRequest request) {
        checkSecret(secret);
        return ResponseEntity.ok(new BotLinkResponse(telegramLinkService.linkChat(request.chatId(), request.code())));
    }

    /** Lets the bot skip the Claude call for chats that aren't linked yet. */
    @PostMapping("/status")
    public ResponseEntity<Map<String, Boolean>> status(@RequestHeader(value = SECRET_HEADER, required = false) String secret,
                                                       @Valid @RequestBody BotChatRequest request) {
        checkSecret(secret);
        return ResponseEntity.ok(Map.of("linked", telegramLinkService.isChatLinked(request.chatId())));
    }

    @PostMapping("/unlink")
    public ResponseEntity<Void> unlink(@RequestHeader(value = SECRET_HEADER, required = false) String secret,
                                       @Valid @RequestBody BotChatRequest request) {
        checkSecret(secret);
        telegramLinkService.unlinkChat(request.chatId());
        return ResponseEntity.noContent().build();
    }

    @PostMapping("/expenses")
    public ResponseEntity<List<BotSavedExpense>> saveExpenses(
            @RequestHeader(value = SECRET_HEADER, required = false) String secret,
            @Valid @RequestBody BotExpenseRequest request) {
        checkSecret(secret);
        return ResponseEntity.ok(telegramLinkService.saveExpenses(request.chatId(), request.expenses()));
    }

    private void checkSecret(String provided) {
        // Fail closed: with no secret configured the bot endpoints are disabled.
        if (botSecret.length < 16 || provided == null
                || !MessageDigest.isEqual(botSecret, provided.getBytes(StandardCharsets.UTF_8))) {
            throw new BotAuthException("Invalid bot credentials");
        }
    }
}
