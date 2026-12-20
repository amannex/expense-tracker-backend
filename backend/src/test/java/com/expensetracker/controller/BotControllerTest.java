package com.expensetracker.controller;

import com.expensetracker.dto.telegram.BotLinkRequest;
import com.expensetracker.exception.BotAuthException;
import com.expensetracker.service.TelegramLinkService;
import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.Mockito.*;

class BotControllerTest {

    private static final String SECRET = "a-long-test-secret-value";
    private final TelegramLinkService service = mock(TelegramLinkService.class);

    @Test
    void rejectsMissingOrWrongSecret() {
        BotController controller = new BotController(service, SECRET);
        BotLinkRequest request = new BotLinkRequest(1L, "ABCD2345");

        assertThatThrownBy(() -> controller.link(null, request)).isInstanceOf(BotAuthException.class);
        assertThatThrownBy(() -> controller.link("wrong", request)).isInstanceOf(BotAuthException.class);
        verifyNoInteractions(service);
    }

    @Test
    void disabledWhenNoSecretConfigured() {
        BotController controller = new BotController(service, "");
        assertThatThrownBy(() -> controller.link("", new BotLinkRequest(1L, "ABCD2345")))
                .isInstanceOf(BotAuthException.class);
    }

    @Test
    void acceptsCorrectSecret() {
        when(service.linkChat(1L, "ABCD2345")).thenReturn("alice");
        BotController controller = new BotController(service, SECRET);

        var response = controller.link(SECRET, new BotLinkRequest(1L, "ABCD2345"));

        assertThat(response.getBody().username()).isEqualTo("alice");
    }
}
