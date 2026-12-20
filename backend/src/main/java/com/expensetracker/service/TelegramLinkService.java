package com.expensetracker.service;

import com.expensetracker.dto.telegram.BotExpenseItem;
import com.expensetracker.dto.telegram.BotSavedExpense;
import com.expensetracker.dto.telegram.LinkCodeResponse;
import com.expensetracker.dto.telegram.TelegramStatusResponse;
import com.expensetracker.exception.TelegramLinkException;
import com.expensetracker.model.Expense;
import com.expensetracker.model.TelegramLink;
import com.expensetracker.model.TelegramLinkCode;
import com.expensetracker.model.User;
import com.expensetracker.repository.TelegramLinkCodeRepository;
import com.expensetracker.repository.TelegramLinkRepository;
import com.expensetracker.repository.UserRepository;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.security.SecureRandom;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.List;
import java.util.Locale;

/**
 * Links a Telegram chat to a user account with a one-time code, and saves
 * expenses the bot extracted for the user that chat belongs to.
 */
@Service
@RequiredArgsConstructor
public class TelegramLinkService {

    static final Duration CODE_TTL = Duration.ofMinutes(10);
    // No 0/O/1/I/L so codes are easy to read and type.
    private static final String ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789";
    private static final int CODE_LENGTH = 8;

    private final SecureRandom random = new SecureRandom();
    private final TelegramLinkRepository linkRepository;
    private final TelegramLinkCodeRepository codeRepository;
    private final UserRepository userRepository;
    private final ExpenseService expenseService;
    private final Clock clock;

    @Transactional
    public LinkCodeResponse createLinkCode(String username) {
        User user = findUser(username);
        Instant now = clock.instant();
        codeRepository.deleteByExpiresAtBefore(now);
        // Only the newest code for a user is valid.
        codeRepository.deleteByUser(user);
        TelegramLinkCode code = codeRepository.save(TelegramLinkCode.builder()
                .code(newCode())
                .user(user)
                .expiresAt(now.plus(CODE_TTL))
                .build());
        return new LinkCodeResponse(code.getCode(), code.getExpiresAt());
    }

    @Transactional(readOnly = true)
    public TelegramStatusResponse status(String username) {
        User user = findUser(username);
        return linkRepository.findByUser(user)
                .map(link -> new TelegramStatusResponse(true, link.getLinkedAt()))
                .orElse(new TelegramStatusResponse(false, null));
    }

    @Transactional
    public void unlinkUser(String username) {
        User user = findUser(username);
        linkRepository.findByUser(user).ifPresent(linkRepository::delete);
    }

    @Transactional(readOnly = true)
    public boolean isChatLinked(Long chatId) {
        return linkRepository.findByChatId(chatId).isPresent();
    }

    @Transactional
    public void unlinkChat(Long chatId) {
        linkRepository.findByChatId(chatId).ifPresent(linkRepository::delete);
    }

    /** Consumes the code and links the chat. Returns the linked username. */
    @Transactional
    public String linkChat(Long chatId, String rawCode) {
        String normalized = rawCode.trim().toUpperCase(Locale.ROOT);
        TelegramLinkCode code = codeRepository.findByCode(normalized)
                .orElseThrow(() -> new TelegramLinkException("Invalid or expired code"));
        if (code.getExpiresAt().isBefore(clock.instant())) {
            codeRepository.delete(code);
            throw new TelegramLinkException("Invalid or expired code");
        }
        User user = code.getUser();
        codeRepository.delete(code);

        // One chat per account and one account per chat: replace any older link on either side.
        linkRepository.findByUser(user).ifPresent(linkRepository::delete);
        linkRepository.findByChatId(chatId).ifPresent(linkRepository::delete);
        linkRepository.flush();

        linkRepository.save(TelegramLink.builder()
                .user(user)
                .chatId(chatId)
                .linkedAt(clock.instant())
                .build());
        return user.getUsername();
    }

    /** Saves expenses for the account linked to this chat, through the normal add-expense logic. */
    @Transactional
    public List<BotSavedExpense> saveExpenses(Long chatId, List<BotExpenseItem> items) {
        TelegramLink link = linkRepository.findByChatId(chatId)
                .orElseThrow(() -> new TelegramLinkException("This chat is not linked to an account"));
        String username = link.getUser().getUsername();
        return items.stream()
                .map(item -> expenseService.createExpense(Expense.builder()
                        .category(item.category())
                        .amount(item.amount())
                        .description(item.description())
                        .date(item.date())
                        .build(), username))
                .map(saved -> new BotSavedExpense(saved.getId(), saved.getCategory(), saved.getAmount(),
                        saved.getDescription(), saved.getDate()))
                .toList();
    }

    private User findUser(String username) {
        return userRepository.findByUsername(username)
                .orElseThrow(() -> new RuntimeException("User not found"));
    }

    private String newCode() {
        StringBuilder sb = new StringBuilder(CODE_LENGTH);
        for (int i = 0; i < CODE_LENGTH; i++) {
            sb.append(ALPHABET.charAt(random.nextInt(ALPHABET.length())));
        }
        return sb.toString();
    }
}
