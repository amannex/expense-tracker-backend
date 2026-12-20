package com.expensetracker.service;

import com.expensetracker.dto.telegram.BotExpenseItem;
import com.expensetracker.dto.telegram.LinkCodeResponse;
import com.expensetracker.exception.TelegramLinkException;
import com.expensetracker.model.Expense;
import com.expensetracker.model.TelegramLink;
import com.expensetracker.model.TelegramLinkCode;
import com.expensetracker.model.User;
import com.expensetracker.repository.TelegramLinkCodeRepository;
import com.expensetracker.repository.TelegramLinkRepository;
import com.expensetracker.repository.UserRepository;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;

import java.math.BigDecimal;
import java.time.Clock;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneOffset;
import java.util.List;
import java.util.Optional;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.*;

class TelegramLinkServiceTest {

    private final Instant now = Instant.parse("2026-12-20T10:00:00Z");
    private TelegramLinkRepository linkRepository;
    private TelegramLinkCodeRepository codeRepository;
    private UserRepository userRepository;
    private ExpenseService expenseService;
    private TelegramLinkService service;
    private final User alice = User.builder().id(1L).username("alice").build();

    @BeforeEach
    void setUp() {
        linkRepository = mock(TelegramLinkRepository.class);
        codeRepository = mock(TelegramLinkCodeRepository.class);
        userRepository = mock(UserRepository.class);
        expenseService = mock(ExpenseService.class);
        service = new TelegramLinkService(linkRepository, codeRepository, userRepository, expenseService,
                Clock.fixed(now, ZoneOffset.UTC));
        when(userRepository.findByUsername("alice")).thenReturn(Optional.of(alice));
        when(codeRepository.save(any())).thenAnswer(inv -> inv.getArgument(0));
    }

    @Test
    void createLinkCodeReturnsReadableCodeThatExpiresInTenMinutes() {
        LinkCodeResponse response = service.createLinkCode("alice");

        assertThat(response.code()).matches("[A-HJ-KM-NP-Z2-9]{8}");
        assertThat(response.expiresAt()).isEqualTo(now.plus(TelegramLinkService.CODE_TTL));
        verify(codeRepository).deleteByUser(alice);
    }

    @Test
    void linkChatConsumesCodeAndLinksChat() {
        TelegramLinkCode code = TelegramLinkCode.builder().code("ABCD2345").user(alice)
                .expiresAt(now.plusSeconds(60)).build();
        when(codeRepository.findByCode("ABCD2345")).thenReturn(Optional.of(code));

        String username = service.linkChat(42L, " abcd2345 ");

        assertThat(username).isEqualTo("alice");
        verify(codeRepository).delete(code);
        ArgumentCaptor<TelegramLink> saved = ArgumentCaptor.forClass(TelegramLink.class);
        verify(linkRepository).save(saved.capture());
        assertThat(saved.getValue().getChatId()).isEqualTo(42L);
        assertThat(saved.getValue().getUser()).isSameAs(alice);
    }

    @Test
    void expiredCodeIsRejected() {
        TelegramLinkCode code = TelegramLinkCode.builder().code("ABCD2345").user(alice)
                .expiresAt(now.minusSeconds(1)).build();
        when(codeRepository.findByCode("ABCD2345")).thenReturn(Optional.of(code));

        assertThatThrownBy(() -> service.linkChat(42L, "ABCD2345")).isInstanceOf(TelegramLinkException.class);
        verify(linkRepository, never()).save(any());
    }

    @Test
    void unknownCodeIsRejected() {
        when(codeRepository.findByCode(any())).thenReturn(Optional.empty());
        assertThatThrownBy(() -> service.linkChat(42L, "NOPE2345")).isInstanceOf(TelegramLinkException.class);
    }

    @Test
    void saveExpensesUsesTheLinkedUserOnly() {
        when(linkRepository.findByChatId(42L)).thenReturn(Optional.of(
                TelegramLink.builder().chatId(42L).user(alice).linkedAt(now).build()));
        when(expenseService.createExpense(any(), eq("alice"))).thenAnswer(inv -> {
            Expense e = inv.getArgument(0);
            e.setId(7L);
            return e;
        });

        var saved = service.saveExpenses(42L, List.of(
                new BotExpenseItem("Food", new BigDecimal("20"), "chai", LocalDate.of(2026, 12, 19))));

        assertThat(saved).hasSize(1);
        assertThat(saved.get(0).id()).isEqualTo(7L);
        verify(expenseService).createExpense(any(), eq("alice"));
    }

    @Test
    void saveExpensesFromUnlinkedChatIsRejected() {
        when(linkRepository.findByChatId(99L)).thenReturn(Optional.empty());
        assertThatThrownBy(() -> service.saveExpenses(99L, List.of(
                new BotExpenseItem("Food", BigDecimal.ONE, "x", LocalDate.now()))))
                .isInstanceOf(TelegramLinkException.class);
        verifyNoInteractions(expenseService);
    }
}
