#include "i2c.h"
#include "ti_msp_dl_config.h"

#define I2C_TIMEOUT 100000

static bool I2C_WaitIdle(void)
{
    int timeout = I2C_TIMEOUT;

    while ((DL_I2C_getControllerStatus(I2C_INST) & DL_I2C_CONTROLLER_STATUS_IDLE) == 0U)
    {
        if (--timeout <= 0)
        {
            return false;
        }
    }

    return true;
}

static bool I2C_WaitBusReady(void)
{
    int timeout = I2C_TIMEOUT;

    while ((DL_I2C_getControllerStatus(I2C_INST) & DL_I2C_CONTROLLER_STATUS_BUSY_BUS) != 0U)
    {
        if (--timeout <= 0)
        {
            return false;
        }
    }

    return true;
}

bool I2C_WriteRegister(uint8_t device_address, uint8_t reg_address, uint8_t value)
{
    if (!I2C_WaitIdle())
    {
        return false;
    }

    DL_I2C_startControllerTransfer(
        I2C_INST,
        device_address,
        DL_I2C_CONTROLLER_DIRECTION_TX,
        2U);

    DL_I2C_transmitControllerData(I2C_INST, reg_address);
    DL_I2C_transmitControllerData(I2C_INST, value);

    return I2C_WaitBusReady();
}

bool I2C_ReadRegisters(uint8_t device_address, uint8_t start_register, uint8_t *buffer, uint16_t length)
{
    uint16_t i;

    if ((buffer == 0) || (length == 0U))
    {
        return false;
    }

    if (!I2C_WaitIdle())
    {
        return false;
    }

    DL_I2C_startControllerTransfer(
        I2C_INST,
        device_address,
        DL_I2C_CONTROLLER_DIRECTION_TX,
        1U);
    DL_I2C_transmitControllerData(I2C_INST, start_register);

    if (!I2C_WaitBusReady())
    {
        return false;
    }

    if (!I2C_WaitIdle())
    {
        return false;
    }

    DL_I2C_startControllerTransfer(
        I2C_INST,
        device_address,
        DL_I2C_CONTROLLER_DIRECTION_RX,
        length);

    if (!I2C_WaitBusReady())
    {
        return false;
    }

    for (i = 0U; i < length; i++)
    {
        int timeout = I2C_TIMEOUT;

        while (DL_I2C_isControllerRXFIFOEmpty(I2C_INST))
        {
            if (--timeout <= 0)
            {
                return false;
            }
        }

        buffer[i] = DL_I2C_receiveControllerData(I2C_INST);
    }

    return true;
}


