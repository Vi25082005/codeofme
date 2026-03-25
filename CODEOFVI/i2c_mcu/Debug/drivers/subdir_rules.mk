################################################################################
# Automatically-generated file. Do not edit!
################################################################################

SHELL = cmd.exe

# Each subdirectory must supply rules for building sources it contributes
drivers/%.o: ../drivers/%.c $(GEN_OPTS) | $(GEN_FILES) $(GEN_MISC_FILES)
	@echo 'Building file: "$<"'
	@echo 'Invoking: Arm Compiler'
	"D:/ccs/tools/compiler/ti-cgt-armllvm_4.0.4.LTS/bin/tiarmclang.exe" -c @"device.opt"  -march=thumbv6m -mcpu=cortex-m0plus -mfloat-abi=soft -mlittle-endian -mthumb -O2 -I"D:/Desktop/CODEOFVI/CODEOFVI/CODEOFVI/i2c_mcu" -I"D:/Desktop/CODEOFVI/CODEOFVI/CODEOFVI/i2c_mcu/Debug" -I"D:/mspm0-sdk-main/source/third_party/CMSIS/Core/Include" -I"D:/mspm0-sdk-main/source" -gdwarf-3 -MMD -MP -MF"drivers/$(basename $(<F)).d_raw" -MT"$(@)"  $(GEN_OPTS__FLAG) -o"$@" "$<"
	@echo 'Finished building: "$<"'
	@echo ' '


