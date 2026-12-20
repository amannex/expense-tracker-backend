package com.expensetracker.exception;

/** The request to a /bot endpoint did not carry the shared bot secret. */
public class BotAuthException extends RuntimeException {
    public BotAuthException(String message) {
        super(message);
    }
}
