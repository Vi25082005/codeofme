#ifndef DRIVERS_UART_H_
#define DRIVERS_UART_H_

#include <stdbool.h>
#include <stdint.h>
#include "mpu6050.h"

void UART_SendChar(uint8_t c);
void UART_SendString(const char *str);
void UART_SendInt(int value);
void UART_SendFloat(double value, int decimals);

void UART_SendTelemetry(double r,double p,double y,double t);
void UART_SendAttitude(const MPU6050_Attitude *att);

bool UART_ReadByte(uint8_t *value);

#endif