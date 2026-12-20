package com.expensetracker.exception;

/** A link code was wrong or expired, or the chat is not linked to any account. */
public class TelegramLinkException extends RuntimeException {
    public TelegramLinkException(String message) {
        super(message);
    }
}
