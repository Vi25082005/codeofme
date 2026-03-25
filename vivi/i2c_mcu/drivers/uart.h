#ifndef DRIVERS_UART_H_
#define DRIVERS_UART_H_

#include <stdbool.h>
#include <stdint.h>

void UART_SendChar(uint8_t c);
void UART_SendString(const char *str);
void UART_SendInt(int value);
void UART_SendFloat(double value, int decimals);
void UART_SendTelemetry(double roll, double pitch, double yaw, double temperature_c);
bool UART_ReadByte(uint8_t *value);

#endif
