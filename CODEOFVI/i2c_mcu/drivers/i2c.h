#ifndef DRIVERS_I2C_H_
#define DRIVERS_I2C_H_

#include <stdbool.h>
#include <stdint.h>

bool I2C_WriteRegister(uint8_t device_address, uint8_t reg_address, uint8_t value);
bool I2C_ReadRegisters(uint8_t device_address, uint8_t start_register, uint8_t *buffer, uint16_t length);

#endif
