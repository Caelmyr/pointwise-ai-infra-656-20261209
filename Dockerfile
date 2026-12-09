FROM gcc:12 AS compiler
WORKDIR /app
COPY Makefile ./
COPY couponbench/distance/scan.c couponbench/distance/scan.c
RUN make

FROM python:3.11-slim
WORKDIR /app
COPY couponbench couponbench
COPY --from=compiler /app/couponbench/distance/scan.so couponbench/distance/scan.so
COPY fixtures fixtures
COPY tests tests
CMD ["python3", "-B", "-m", "couponbench", "fixtures/coupons.cpn"]
