# Điều chỉnh ranh giới mô-đun để giảm số điểm cần thay đổi

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Nhận diện **Shotgun Surgery (thay đổi phân tán)**: một yêu cầu nghiệp vụ nhỏ buộc phải sửa nhiều vị trí vì cùng một quy tắc hoặc quyết định đang bị sao chép.
- Phân biệt **fan-out thay đổi hợp lý** với Shotgun Surgery; không coi mọi PR chạm nhiều mô-đun là code smell.
- Truy tìm quy tắc trùng lặp, điều kiện lặp, type mapping, cấu hình và điểm phối hợp khiến một quyết định không có chủ sở hữu rõ.
- Xác định ranh giới mô-đun theo **trách nhiệm nghiệp vụ, quyền sở hữu dữ liệu, lý do thay đổi và hướng phụ thuộc**; tránh gom mọi thứ vào một module common.
- Thực hành với ví dụ Java 17: đưa chính sách VAT bị sao chép ở checkout, invoice và reporting về một mô-đun có hợp đồng rõ.
- Bảo vệ dữ liệu lịch sử bằng **snapshot phiên bản chính sách**, tránh tính lại hóa đơn cũ theo quy tắc hiện tại.
- Kiểm chứng bằng characterization test, contract test, integration test, lịch sử thay đổi và chỉ số fan-out/co-change.
- Chọn Move Method, Extract Class, Extract Module, Introduce Parameter Object, Strategy, Adapter hoặc giữ ranh giới độc lập theo bằng chứng.

## 1. Shotgun Surgery là gì?

**Shotgun Surgery** xảy ra khi một thay đổi về một quy tắc hoặc quyết định nghiệp vụ buộc người phát triển phải sửa nhiều vị trí rải rác. Mỗi nơi chỉ cần một chỉnh sửa nhỏ, nhưng người thực hiện phải tìm và cập nhật tất cả nơi đang chứa cùng tri thức.

Ví dụ, doanh nghiệp thay đổi cách làm tròn thuế VAT. Quy tắc đó đang được cài riêng trong:

- Checkout để hiển thị tổng tiền trước khi đặt hàng.
- Invoice để chốt và lưu hóa đơn.
- Reporting để tổng hợp số thuế.
- Refund để phân bổ khoản thuế khi hoàn một phần đơn hàng.

Nếu mỗi mô-đun tự viết điều kiện và phép tính, cùng một yêu cầu có thể buộc sửa bốn nơi, bốn bộ test và nhiều caller. Bỏ sót một nơi có thể khiến checkout hiển thị một số tiền nhưng hóa đơn ghi một số tiền khác.

**Nhiều file bị thay đổi không tự chứng minh Shotgun Surgery.** Một thay đổi hợp đồng API có thể cần cập nhật server, client, tài liệu và test; đó là fan-out hợp lý nếu mỗi thành phần thực hiện một trách nhiệm riêng. Smell xuất hiện khi **cùng một quyết định bị sở hữu hoặc sao chép ở nhiều nơi**, nên một thay đổi phải tìm và sửa nhiều bản của cùng quy tắc.

> **Câu hỏi chẩn đoán:** Một yêu cầu thay đổi một quy tắc nghiệp vụ cần cập nhật bao nhiêu nơi đang tự quyết định quy tắc đó, và vì sao những nơi ấy cùng phải biết chi tiết này?

Trong module Software Design – Design Problem – Code Smell, ta tìm dấu hiệu về trách nhiệm và khả năng bảo trì, sau đó kiểm chứng bằng ngữ cảnh, test, lịch sử và chỉ số trước khi chọn kỹ thuật refactoring.

## 2. Phân biệt Shotgun Surgery với fan-out hợp lý

| Tình huống | Có thể là Shotgun Surgery | Có thể là fan-out hợp lý |
| --- | --- | --- |
| Thay đổi VAT | Cùng một công thức bị sao chép trong checkout, invoice và report | Một policy có owner; invoice lưu snapshot, report đọc số đã ghi |
| Thêm field API | Mỗi controller tự ánh xạ cùng field theo quy tắc riêng | Server, client, schema và tài liệu cùng cập nhật một contract |
| Thêm trạng thái đơn hàng | Nhiều module tự diễn giải trạng thái giống nhau, không thống nhất | Mỗi bounded context có state machine riêng vì trách nhiệm khác nhau |
| Đổi tên domain concept | Tên và điều kiện bị hard-code ở nhiều nơi | Adapter ngoài chuyển đổi theo contract riêng |
| Thêm loại báo cáo | Phải thêm cùng phép tính trong nhiều renderer | Mỗi renderer có định dạng và test riêng nhưng dùng chung dữ liệu |
| Thay chính sách quyền | Mỗi controller tự viết lại điều kiện quyền | Các boundary cần test riêng, nhưng quyết định quyền có owner phù hợp |
| Thay event schema | Consumer tự parse cùng schema theo cách không thống nhất | Producer, consumer và contract version được cập nhật có kế hoạch |

**Mục tiêu không phải làm mọi yêu cầu chỉ chạm một mô-đun.** Mục tiêu là mỗi quyết định có một owner phù hợp, còn các mô-đun khác sử dụng hợp đồng rõ ràng.

### 2.1. Ba dấu hiệu mạnh

1. **Một quy tắc, nhiều bản sao:** cùng predicate, công thức hoặc bảng ánh xạ được viết ở nhiều nơi.
2. **Một thay đổi, nhiều điểm sửa có cùng lý do:** các điểm sửa không đại diện cho trách nhiệm độc lập mà chỉ giữ đồng bộ cùng một quyết định.
3. **Lỗi do bỏ sót một bản sao:** một module được cập nhật, module khác vẫn dùng quy tắc cũ.

### 2.2. Những phản chứng cần tìm

- Các mô-đun có thực sự dùng cùng khái niệm và cùng thời điểm hiệu lực không?
- Có module nào cần chính sách khác vì bounded context khác không?
- Các bản sao có chủ đích để giữ dữ liệu lịch sử hoặc snapshot không?
- Có API, schema hoặc framework buộc nhiều thành phần cùng cập nhật không?
- Việc gom về một owner có tạo dependency ngược, vòng phụ thuộc hoặc shared module quá lớn không?

**Đừng hợp nhất hai quy tắc chỉ vì chúng có cùng công thức ở hiện tại.** Hai quy tắc có thể cùng dùng 10% nhưng thuộc hai chính sách thuế, hai quốc gia hoặc hai thời điểm pháp lý khác nhau.

## 3. Vì sao thay đổi bị phân tán?

### 3.1. Quy tắc nghiệp vụ bị sao chép

Một điều kiện như:

```java
if (taxable && customerType != EXEMPT) {
    tax = baseAmount * 10 / 100;
}
```

có thể được copy vào nhiều service. Khi tỷ lệ hoặc điều kiện miễn thuế đổi, từng bản sao phải được cập nhật.

### 3.2. Dữ liệu và hành vi bị chia cắt sai ranh giới

Một module sở hữu dữ liệu nhưng module khác phải biết cấu trúc field và tự áp dụng quy tắc. Khi cấu trúc dữ liệu đổi, nhiều caller phải sửa theo.

### 3.3. Quyết định được đặt ở tầng gọi thay vì owner

Controller, job hoặc report tự quyết định cách tính phí, thuế hay trạng thái thay vì gọi policy có trách nhiệm rõ. Mỗi entry point lại phát triển một phiên bản gần giống.

### 3.4. Cấu hình và type code bị lặp

Các module tự định nghĩa mã loại thuế, ngưỡng, hệ số và mapping. Một thay đổi cấu hình phải tìm kiếm nhiều file hoặc nhiều biến môi trường.

### 3.5. Mô-đun phụ thuộc vào chi tiết của nhau

Một module gọi nhiều helper nội bộ của module khác hoặc truy cập trực tiếp dữ liệu persistence. Khi thay đổi cấu trúc xảy ra, các caller bị kéo theo.

### 3.6. Thiếu hợp đồng và quyền sở hữu

Không rõ ai chịu trách nhiệm duy trì quy tắc. Mỗi nhóm tự sửa phần họ nhìn thấy, khiến một quyết định nghiệp vụ bị phân tán theo tổ chức hoặc theo lịch sử code.

### 3.7. Abstraction quá tổng quát không có owner

Một module common có thể chứa các hàm tính thuế, tính phí, format invoice và kiểm tra eligibility được nhiều module gọi. Nếu không có domain owner và hợp đồng rõ, nó có thể trở thành nơi tập trung phụ thuộc nhưng không sở hữu nghiệp vụ.

## 4. Ví dụ xuyên suốt: quy tắc VAT được sao chép qua nhiều mô-đun

Giả sử ứng dụng bán hàng có bốn mô-đun:

- checkout: tạo báo giá trước khi khách đặt hàng.
- invoice: chốt và lưu hóa đơn.
- reporting: tổng hợp số liệu thuế theo kỳ.
- refund: xử lý hoàn tiền và phân bổ khoản thuế đã ghi trên hóa đơn gốc.

Quy tắc minh họa trong bài:

- Một dòng hàng có mã SKU, giá trị chịu thuế VND và nhóm thuế.
- Nhóm STANDARD chịu VAT 10%.
- Nhóm EXEMPT có thuế bằng 0.
- Thuế từng dòng được làm tròn đến đồng VND gần nhất bằng HALF_UP.
- Tổng thuế là tổng các khoản thuế đã làm tròn theo từng dòng.
- Giá trị đầu vào không âm; mã dòng và nhóm thuế phải hợp lệ.
- Khi hóa đơn được chốt, hệ thống lưu **số thuế và phiên bản chính sách** đã dùng.
- Báo cáo lịch sử và hoàn tiền dựa trên **số liệu đã chốt**, không tự tính lại theo tỷ lệ hiện tại.

Đây là quy tắc giả định để học thiết kế. Hệ thống thật phải xác nhận luật thuế, phạm vi chịu thuế, thuế suất theo thời gian, cách làm tròn, thuế nhiều cấp, miễn giảm, tiền tệ và quy định lưu trữ.

### 4.1. Một thay đổi nghiệp vụ cụ thể

Giả sử cơ quan quản lý yêu cầu thay đổi cách làm tròn thuế từ làm tròn xuống sang HALF_UP, áp dụng từ một ngày hiệu lực mới.

Nếu công thức nằm trong bốn mô-đun, nhóm phải tìm tất cả bản sao và cập nhật. Nếu bỏ sót reporting hoặc refund, số liệu có thể sai.

Để kiểm chứng refactoring, hãy tách hai việc thành hai bước. **Bước cấu trúc:** chuyển công thức hiện tại còn dùng DOWN về một policy nhưng giữ nguyên kết quả, rồi chạy parity test giữa các module cũ và policy mới. **Bước nghiệp vụ:** sau khi các caller đã dùng policy chung, đổi DOWN thành HALF_UP theo ngày hiệu lực và cập nhật test biên tại một owner. Ví dụ sau trình bày trạng thái cuối sau cả hai bước; nếu chỉ refactor, không đổi rounding cùng lúc.

Tuy nhiên, **hóa đơn đã chốt trước ngày hiệu lực không được tự động tính lại**. Đây là điểm quan trọng: gom quy tắc dùng cho giao dịch mới không có nghĩa xóa snapshot lịch sử.

## 5. Trước refactoring: cùng quy tắc nằm ở nhiều mô-đun

Để thấy vấn đề, xét các đoạn Java minh họa. Các class thuộc những package/mô-đun khác nhau, nhưng tự cài cùng một quyết định.

### 5.1. Checkout tự tính VAT

```java
final class CheckoutTaxCalculator {
    long taxVnd(long taxableBaseVnd, boolean exempt) {
        if (taxableBaseVnd < 0L) {
            throw new IllegalArgumentException("Negative base");
        }
        if (exempt) {
            return 0L;
        }

        return java.math.BigDecimal.valueOf(taxableBaseVnd)
            .multiply(new java.math.BigDecimal("0.10"))
            .setScale(0, java.math.RoundingMode.DOWN)
            .longValueExact();
    }
}
```

### 5.2. Invoice có bản sao gần giống

```java
final class InvoiceTaxCalculator {
    long taxVnd(long taxableBaseVnd, boolean exempt) {
        if (taxableBaseVnd < 0L) {
            throw new IllegalArgumentException("Negative base");
        }
        if (exempt) {
            return 0L;
        }

        return java.math.BigDecimal.valueOf(taxableBaseVnd)
            .multiply(new java.math.BigDecimal("0.10"))
            .setScale(0, java.math.RoundingMode.DOWN)
            .longValueExact();
    }
}
```

### 5.3. Reporting tự tính lại thay vì dùng số đã chốt

```java
final class ReportTaxCalculator {
    long taxForRow(long taxableBaseVnd, boolean exempt) {
        if (taxableBaseVnd < 0L) {
            throw new IllegalArgumentException("Negative base");
        }
        if (exempt) {
            return 0L;
        }

        return java.math.BigDecimal.valueOf(taxableBaseVnd)
            .multiply(new java.math.BigDecimal("0.10"))
            .setScale(0, java.math.RoundingMode.DOWN)
            .longValueExact();
    }
}
```

### 5.4. Refund tự tính thay vì phân bổ từ hóa đơn

```java
final class RefundTaxCalculator {
    long taxVnd(long refundedTaxableBaseVnd, boolean exempt) {
        if (refundedTaxableBaseVnd < 0L) {
            throw new IllegalArgumentException("Negative base");
        }
        if (exempt) {
            return 0L;
        }

        return java.math.BigDecimal.valueOf(refundedTaxableBaseVnd)
            .multiply(new java.math.BigDecimal("0.10"))
            .setScale(0, java.math.RoundingMode.DOWN)
            .longValueExact();
    }
}
```

Những đoạn này giống nhau về công thức và điều kiện. Nhưng reporting và refund còn có vấn đề nghiệp vụ sâu hơn: chúng tính lại từ base hiện tại thay vì đọc số thuế đã chốt trên hóa đơn gốc. Nếu thuế suất hoặc cách làm tròn đổi, báo cáo và hoàn tiền lịch sử có thể thay đổi.

### 5.5. Một yêu cầu đổi rounding kéo theo những gì?

| Vị trí | Việc cần làm trước refactoring | Rủi ro bỏ sót |
| --- | --- | --- |
| Checkout | Đổi RoundingMode.DOWN | Báo giá không khớp hóa đơn |
| Invoice | Đổi cùng công thức | Tiền chốt khác báo giá |
| Reporting | Đổi công thức và cách tổng hợp | Báo cáo lịch sử bị tính lại |
| Refund | Đổi cách tính phần hoàn | Số hoàn không khớp hóa đơn gốc |
| Test | Cập nhật nhiều bộ test riêng | Mỗi module có expected khác nhau |

Số module cần sửa không phải vấn đề duy nhất. **Mỗi module đang tự sở hữu một bản quyết định thuế**, và một số module đang tính sai thời điểm dữ liệu.

## 6. Bản đồ thay đổi trước khi sửa

Một cách chẩn đoán hữu ích là lập bản đồ từ **yêu cầu → quy tắc → nơi cài đặt → caller**.

| Yêu cầu | Quy tắc | Nơi đang cài | Caller chịu ảnh hưởng |
| --- | --- | --- | --- |
| Thay rounding | Cách làm tròn VAT | Checkout calculator | Checkout endpoint |
| Thay rounding | Cách làm tròn VAT | Invoice calculator | Invoice creation |
| Thay rounding | Cách làm tròn VAT | Report calculator | Monthly report |
| Thay rounding | Cách làm tròn VAT | Refund calculator | Refund workflow |
| Thay rate | Thuế suất 10% | Nhiều literal/config | Tất cả module |
| Thay exemption | Điều kiện miễn thuế | Nhiều boolean/conditional | Tất cả module |

Bản đồ giúp đặt câu hỏi:

- Có một rule owner không?
- Các bản sao có thật sự phải giống nhau không?
- Mô-đun nào có quyền xác định chính sách thuế?
- Module nào chỉ cần dùng kết quả đã tính?
- Dữ liệu lịch sử cần được giữ nguyên ra sao?

**Không bắt đầu bằng việc chuyển cả bốn calculator vào một SharedUtils.** Trước hết cần xác định module có trách nhiệm với chính sách thuế.

## 7. Xác định owner và ranh giới mô-đun

Một ranh giới phù hợp cần trả lời ba câu hỏi:

1. **Ai sở hữu quy tắc?** Nhóm/module nào có thẩm quyền cập nhật VAT?
2. **Ai sở hữu dữ liệu?** Ai lưu phiên bản thuế suất, thời điểm hiệu lực và kết quả đã chốt?
3. **Ai tiêu thụ kết quả?** Module nào cần tính mới, module nào chỉ đọc snapshot lịch sử?

Trong ví dụ, ta giả định có một module tax-policy sở hữu chính sách VAT dùng chung cho các giao dịch mới trong cùng bounded context.

### 7.1. Ranh giới trước

```mermaid
flowchart TD
    C["checkout"] --> CC["CheckoutTaxCalculator"]
    I["invoice"] --> IC["InvoiceTaxCalculator"]
    R["reporting"] --> RC["ReportTaxCalculator"]
    F["refund"] --> FC["RefundTaxCalculator"]
    CC --> X1["VAT 10% + rounding copy"]
    IC --> X2["VAT 10% + rounding copy"]
    RC --> X3["VAT 10% + rounding copy"]
    FC --> X4["VAT 10% + rounding copy"]
```

Mỗi mô-đun đang chứa một phiên bản quy tắc.

### 7.2. Ranh giới sau

```mermaid
flowchart TD
    T["tax-policy module"] --> API["TaxPolicy contract"]
    API --> C["checkout"]
    API --> I["invoice creation"]
    I --> SNAP["Persisted tax snapshot + policy version"]
    SNAP --> R["reporting"]
    SNAP --> F["refund"]
    C --> I
```

Hướng phụ thuộc:

- tax-policy không phụ thuộc ngược vào checkout, invoice, reporting hay refund.
- Checkout và invoice creation gọi hợp đồng tính thuế để tạo kết quả mới.
- Invoice lưu snapshot thuế và phiên bản chính sách đã dùng.
- Reporting tổng hợp snapshot.
- Refund phân bổ dựa trên khoản thuế của hóa đơn gốc và quy tắc hoàn tiền đã xác nhận.

**Không nhất thiết mọi module đều phải gọi TaxPolicy.** Nếu module chỉ cần đọc kết quả đã chốt, gọi policy hiện tại có thể là sai.

### 7.3. Khi nào không nên tạo module dùng chung?

Không tạo tax-policy chỉ vì thấy bốn công thức giống nhau. Nếu checkout và invoice thuộc hai bounded context có luật, quyền sở hữu hoặc thời điểm hiệu lực khác nhau, việc dùng chung một policy có thể tạo coupling sai.

Cần kiểm chứng:

- Hai nhóm nghiệp vụ có cùng định nghĩa taxable base không?
- Cùng một thuế suất và cùng quy tắc làm tròn có thực sự áp dụng không?
- Có khác biệt theo pháp nhân, quốc gia, loại giao dịch hoặc ngày hiệu lực không?
- Ai có quyền phát hành phiên bản chính sách?
- Có thể có một hợp đồng dùng chung nhưng nhiều policy implementation có tên miền rõ không?

**Chia sẻ code không tự chứng minh chia sẻ trách nhiệm nghiệp vụ.**

## 8. Sau refactoring: một hợp đồng chính sách thuế có kiểu rõ ràng

Ta tạo các kiểu dữ liệu thể hiện đơn vị và ý nghĩa. Ví dụ dùng Java 17; các class public đặt trong file tương ứng cùng package.

### 8.1. Nhóm thuế và dữ liệu dòng

```java
enum TaxCategory {
    STANDARD,
    EXEMPT
}

record TaxLine(
    String lineId,
    long taxableBaseVnd,
    TaxCategory category
) {
    TaxLine {
        if (lineId == null || lineId.isBlank()) {
            throw new IllegalArgumentException("Missing lineId");
        }
        if (taxableBaseVnd < 0L) {
            throw new IllegalArgumentException("Negative tax base");
        }
        if (category == null) {
            throw new IllegalArgumentException("Missing tax category");
        }
    }
}
```

TaxLine đại diện đầu vào tính thuế của một dòng. Nó không chứa SKU đầy đủ, thông tin khách hàng, HTTP request hoặc dữ liệu persistence nếu policy không cần.

### 8.2. Snapshot thuế suất có phiên bản

```java
import java.math.BigDecimal;
import java.time.LocalDate;
import java.util.Objects;

record TaxRateSnapshot(
    String version,
    BigDecimal standardRate,
    LocalDate effectiveFrom
) {
    TaxRateSnapshot {
        if (version == null || version.isBlank()) {
            throw new IllegalArgumentException("Missing version");
        }
        Objects.requireNonNull(standardRate, "standardRate");
        Objects.requireNonNull(effectiveFrom, "effectiveFrom");

        if (standardRate.signum() < 0
                || standardRate.compareTo(BigDecimal.ONE) > 0) {
            throw new IllegalArgumentException("Invalid tax rate");
        }
    }
}
```

Snapshot có phiên bản và ngày hiệu lực để một giao dịch có thể ghi lại **chính sách nào đã được sử dụng**. Trong hệ thống thật, cần quản lý nguồn phát hành, kiểm soát cấu hình và lịch sử phiên bản theo yêu cầu pháp lý.

### 8.3. Kết quả theo từng dòng và tổng thuế

```java
record TaxLineResult(String lineId, long taxVnd) {
    TaxLineResult {
        if (lineId == null || lineId.isBlank()) {
            throw new IllegalArgumentException("Missing lineId");
        }
        if (taxVnd < 0L) {
            throw new IllegalArgumentException("Negative tax");
        }
    }
}

record TaxBreakdown(
    java.util.List<TaxLineResult> lines,
    long totalTaxVnd,
    String policyVersion
) {
    TaxBreakdown {
        lines = java.util.List.copyOf(lines);
        if (totalTaxVnd < 0L) {
            throw new IllegalArgumentException("Negative total tax");
        }
        if (policyVersion == null || policyVersion.isBlank()) {
            throw new IllegalArgumentException("Missing policy version");
        }
    }
}
```

Kết quả chứa cả chi tiết từng dòng và tổng, để invoice có thể lưu số liệu đã chốt và reporting có thể đối soát. Trong hệ thống thật, cần bảo vệ tính nhất quán giữa tổng và các dòng, có thể tính tổng trong constructor/factory hoặc dùng một aggregate bất biến có invariant mạnh hơn.

### 8.4. Hợp đồng TaxPolicy

```java
import java.util.List;

interface TaxPolicy {
    TaxBreakdown calculate(
        List<TaxLine> lines,
        TaxRateSnapshot rates
    );
}
```

Hợp đồng này có một mục đích rõ: tính thuế cho một tập dòng với **snapshot chính sách xác định**.

Nó không nhận InvoiceRepository, HttpRequest hoặc CustomerController. Policy thuần có thể kiểm thử độc lập và không buộc module thuế biết cách checkout hoặc lưu hóa đơn.

## 9. Một nơi thực thi công thức: StandardVatPolicy

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

final class StandardVatPolicy implements TaxPolicy {
    @Override
    public TaxBreakdown calculate(
            List<TaxLine> lines,
            TaxRateSnapshot rates
    ) {
        Objects.requireNonNull(lines, "lines");
        Objects.requireNonNull(rates, "rates");

        if (lines.isEmpty()) {
            throw new IllegalArgumentException("No tax lines");
        }

        List<TaxLineResult> results = new ArrayList<>();
        long total = 0L;

        for (TaxLine line : lines) {
            Objects.requireNonNull(line, "line");

            long tax = switch (line.category()) {
                case EXEMPT -> 0L;
                case STANDARD -> BigDecimal
                    .valueOf(line.taxableBaseVnd())
                    .multiply(rates.standardRate())
                    .setScale(0, RoundingMode.HALF_UP)
                    .longValueExact();
            };

            results.add(new TaxLineResult(line.lineId(), tax));
            total = Math.addExact(total, tax);
        }

        return new TaxBreakdown(
            results,
            total,
            rates.version()
        );
    }
}
```

Điểm quan trọng:

- Quy tắc miễn thuế và rounding nằm ở một owner.
- Thuế được tính và làm tròn theo từng dòng, sau đó mới cộng tổng theo đặc tả ví dụ.
- Math.addExact phát hiện overflow thay vì âm thầm wrap.
- BigDecimal dùng số thập phân chính xác, tránh sai số nhị phân của double.
- Kết quả ghi rõ phiên bản policy.

**Đây không phải lời khẳng định rằng mọi loại thuế đều làm tròn theo dòng.** Nếu luật yêu cầu làm tròn theo tổng hóa đơn, policy phải phản ánh đúng hợp đồng đó. Thay đổi rounding là thay đổi nghiệp vụ; refactoring chỉ di chuyển quy tắc hiện có.

## 10. Module tiêu thụ hợp đồng thay vì sao chép quy tắc

### 10.1. Checkout gọi TaxPolicy để tạo báo giá

```java
import java.util.List;
import java.util.Objects;

record CheckoutTaxQuote(TaxBreakdown taxBreakdown) {}

final class CheckoutTaxService {
    private final TaxPolicy taxPolicy;
    private final TaxRateSnapshot currentRates;

    CheckoutTaxService(
        TaxPolicy taxPolicy,
        TaxRateSnapshot currentRates
    ) {
        this.taxPolicy = Objects.requireNonNull(taxPolicy);
        this.currentRates = Objects.requireNonNull(currentRates);
    }

    CheckoutTaxQuote quote(List<TaxLine> lines) {
        return new CheckoutTaxQuote(
            taxPolicy.calculate(lines, currentRates)
        );
    }
}
```

Checkout không còn tự quyết định VAT 10% hay cách làm tròn. Nó phối hợp đầu vào và nhận kết quả theo hợp đồng.

### 10.2. Invoice lưu snapshot thay vì tính lại

```java
import java.util.List;

record InvoiceTaxSnapshot(
    List<TaxLineResult> lines,
    long totalTaxVnd,
    String policyVersion
) {
    InvoiceTaxSnapshot {
        lines = List.copyOf(lines);
    }

    static InvoiceTaxSnapshot from(TaxBreakdown breakdown) {
        return new InvoiceTaxSnapshot(
            breakdown.lines(),
            breakdown.totalTaxVnd(),
            breakdown.policyVersion()
        );
    }
}
```

Khi invoice được chốt, ứng dụng lưu InvoiceTaxSnapshot cùng dữ liệu giao dịch theo ranh giới transaction phù hợp. Khi đọc lại hóa đơn, không gọi TaxPolicy hiện tại để tính lại số thuế lịch sử.

### 10.3. Reporting tổng hợp số liệu đã chốt

```java
import java.util.List;

final class TaxReportService {
    long totalTaxForInvoices(List<InvoiceTaxSnapshot> invoices) {
        long total = 0L;
        for (InvoiceTaxSnapshot invoice : invoices) {
            total = Math.addExact(total, invoice.totalTaxVnd());
        }
        return total;
    }
}
```

Reporting chịu trách nhiệm tổng hợp số liệu đã ghi, không sở hữu công thức VAT. Nếu báo cáo cần phân tích theo nhóm thuế, nó có thể dùng lines đã lưu.

### 10.4. Refund dựa trên hóa đơn gốc

Refund không nên tự lấy tỷ lệ hiện hành rồi tính lại thuế của giao dịch cũ. Nó cần sử dụng số thuế đã chốt và quy tắc phân bổ hoàn tiền được xác nhận.

Một ví dụ tối giản:

```java
final class RefundTaxAllocator {
    long taxToRefund(long originalLineTaxVnd, int refundedUnits,
                     int originalUnits) {
        if (originalLineTaxVnd < 0L
                || refundedUnits < 0
                || originalUnits <= 0
                || refundedUnits > originalUnits) {
            throw new IllegalArgumentException("Invalid refund input");
        }

        return java.math.BigDecimal.valueOf(originalLineTaxVnd)
            .multiply(java.math.BigDecimal.valueOf(refundedUnits))
            .divide(
                java.math.BigDecimal.valueOf(originalUnits),
                0,
                java.math.RoundingMode.HALF_UP
            )
            .longValueExact();
    }
}
```

Đây là một chính sách phân bổ minh họa, không phải cách hoàn thuế bắt buộc. Hệ thống thật phải xét số lượng đã hoàn trước đó, hàng trả một phần, phân bổ chiết khấu, làm tròn tích lũy và quy định hóa đơn. Điểm học tập là Refund không tự sao chép công thức tính thuế mới; nó dùng snapshot gốc và một quy tắc hoàn tiền riêng có owner.

## 11. Ranh giới mô-đun sau refactoring

Một bố cục package/module có thể là:

```text
tax-policy/
  api/
    TaxPolicy.java
    TaxLine.java
    TaxRateSnapshot.java
    TaxBreakdown.java
    TaxLineResult.java
  internal/
    StandardVatPolicy.java

checkout/
  CheckoutTaxService.java

invoice/
  InvoiceTaxSnapshot.java
  InvoiceCreationService.java

reporting/
  TaxReportService.java

refund/
  RefundTaxAllocator.java
```

Đây là một cách tổ chức gợi ý, không phải cấu trúc bắt buộc. Trong modular monolith, module có thể là Java module hoặc package được bảo vệ bởi architecture tests. Không cần tách thành microservice chỉ để có một nơi sở hữu policy.

### 11.1. Hướng phụ thuộc

- tax-policy không phụ thuộc ngược vào checkout, invoice, reporting hay refund.
- checkout phụ thuộc hợp đồng tax-policy.
- invoice nhận và lưu snapshot kết quả.
- reporting đọc snapshot để tổng hợp.
- refund dùng dữ liệu invoice gốc và refund policy.
- Composition root chọn implementation và phiên bản cấu hình.

**Không tạo dependency vòng** kiểu tax-policy -> invoice -> tax-policy. Nếu policy cần dữ liệu hóa đơn, hãy xác định lại input contract hoặc owner; không để module policy truy cập repository của consumer.

### 11.2. Một module dùng chung cần có owner thật

Tên shared, common hoặc utils không tự tạo ra ranh giới kiến trúc. Module có giá trị cần:

- Một nhóm chịu trách nhiệm duy trì hợp đồng.
- Quy tắc có ý nghĩa nghiệp vụ rõ.
- API nhỏ và đủ ổn định.
- Hướng phụ thuộc một chiều.
- Chính sách versioning và thay đổi cấu hình.
- Test contract cho consumer.
- Quy định dữ liệu lịch sử và hiệu lực.

Nếu module thuế chứa formatter PDF, logic HTTP, truy vấn invoice và kiểm tra quyền người dùng, nó có thể trở thành Large Class ở cấp module thay vì giải quyết Shotgun Surgery.

## 12. Vì sao không nên để Reporting và Refund gọi policy hiện tại?

### 12.1. Dữ liệu lịch sử phải giữ kết quả tại thời điểm chốt

Giả sử hóa đơn được chốt ở phiên bản VAT-2026-A với tỷ lệ 10%. Sau đó quy tắc đổi thành VAT-2027-B với tỷ lệ khác.

Nếu Reporting gọi policy hiện tại để tính lại hóa đơn cũ, báo cáo của kỳ trước có thể đổi dù giao dịch không đổi. Điều đó phá tính tái lập và khả năng kiểm toán.

### 12.2. Snapshot và policy phục vụ hai mục đích khác nhau

- **Policy:** tính một giao dịch mới theo bộ quy tắc được chọn.
- **Snapshot:** lưu kết quả đã được áp dụng cho một giao dịch cụ thể.
- **Reporting:** tổng hợp snapshot.
- **Refund:** phân bổ lại giá trị dựa trên snapshot và quy tắc hoàn tiền.

Tách những khái niệm này giúp tránh một lần đổi policy hiện tại làm biến đổi dữ liệu lịch sử.

### 12.3. Nếu cần tái tính lịch sử thì phải là use case có chủ đích

Có thể có nghiệp vụ điều chỉnh hóa đơn hoặc tái lập báo cáo. Khi đó phải chỉ rõ:

- Có dùng phiên bản policy cũ hay phiên bản mới?
- Có tạo bản ghi điều chỉnh mới hay sửa dữ liệu cũ?
- Ai được phép thực hiện?
- Có audit và liên kết tới giao dịch gốc không?
- Báo cáo trước/sau điều chỉnh được biểu diễn thế nào?

Không dùng một hàm calculateTax chung để ngầm thay đổi lịch sử.

## 13. Kiểm chứng bằng JUnit 5

Sau khi di chuyển rule, cần test policy, consumer, snapshot và hợp đồng module. Test không chỉ xác nhận số tiền mà còn bảo vệ ranh giới.

### 13.1. Test policy: taxable, exempt, rounding và overflow

```java
import static org.junit.jupiter.api.Assertions.*;
import java.math.BigDecimal;
import java.time.LocalDate;
import java.util.List;
import org.junit.jupiter.api.Test;

class StandardVatPolicyTest {
    private final TaxPolicy policy = new StandardVatPolicy();

    private final TaxRateSnapshot rates =
        new TaxRateSnapshot(
            "VAT-2026-A",
            new BigDecimal("0.10"),
            LocalDate.of(2026, 1, 1)
        );

    @Test
    void calculatesTaxForStandardLine() {
        TaxBreakdown result = policy.calculate(
            List.of(new TaxLine("L-1", 100_000L, TaxCategory.STANDARD)),
            rates
        );

        assertEquals(10_000L, result.totalTaxVnd());
        assertEquals("VAT-2026-A", result.policyVersion());
    }

    @Test
    void exemptLineHasNoTax() {
        TaxBreakdown result = policy.calculate(
            List.of(new TaxLine("L-2", 100_000L, TaxCategory.EXEMPT)),
            rates
        );

        assertEquals(0L, result.totalTaxVnd());
    }

    @Test
    void roundsHalfUpPerLine() {
        TaxBreakdown result = policy.calculate(
            List.of(new TaxLine("L-3", 105L, TaxCategory.STANDARD)),
            rates
        );

        assertEquals(11L, result.totalTaxVnd());
    }

    @Test
    void rejectsEmptyLinesAndInvalidBase() {
        assertThrows(
            IllegalArgumentException.class,
            () -> policy.calculate(List.of(), rates)
        );

        assertThrows(
            IllegalArgumentException.class,
            () -> new TaxLine("L-4", -1L, TaxCategory.STANDARD)
        );
    }

    @Test
    void detectsTotalOverflow() {
        TaxRateSnapshot fullRate =
            new TaxRateSnapshot(
                "VAT-100",
                BigDecimal.ONE,
                LocalDate.of(2026, 1, 1)
            );

        assertThrows(
            ArithmeticException.class,
            () -> policy.calculate(
                List.of(
                    new TaxLine("L-5", Long.MAX_VALUE, TaxCategory.STANDARD),
                    new TaxLine("L-6", 1L, TaxCategory.STANDARD)
                ),
                fullRate
            )
        );
    }
}
```

Test rounding 105 × 10% = 10.5, làm tròn HALF_UP thành 11. Đây là test bảo vệ quy tắc minh họa, không chứng minh cách làm tròn phù hợp với mọi luật thuế.

### 13.2. Test checkout sử dụng policy được tiêm vào

```java
import static org.junit.jupiter.api.Assertions.*;
import java.math.BigDecimal;
import java.time.LocalDate;
import java.util.List;
import org.junit.jupiter.api.Test;

class CheckoutTaxServiceTest {
    @Test
    void quoteUsesTheConfiguredPolicyVersion() {
        TaxRateSnapshot rates = new TaxRateSnapshot(
            "VAT-2026-A",
            new BigDecimal("0.10"),
            LocalDate.of(2026, 1, 1)
        );

        CheckoutTaxService service =
            new CheckoutTaxService(new StandardVatPolicy(), rates);

        CheckoutTaxQuote quote = service.quote(
            List.of(
                new TaxLine("L-1", 100_000L, TaxCategory.STANDARD)
            )
        );

        assertEquals(10_000L, quote.taxBreakdown().totalTaxVnd());
        assertEquals(
            "VAT-2026-A",
            quote.taxBreakdown().policyVersion()
        );
    }
}
```

Test này chứng minh service dùng policy và snapshot được cung cấp. Nó không chứng minh composition root production luôn chọn đúng phiên bản; cần integration/configuration test nếu có nhiều môi trường hoặc tenant.

### 13.3. Test invoice giữ snapshot lịch sử

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.List;
import org.junit.jupiter.api.Test;

class InvoiceTaxSnapshotTest {
    @Test
    void snapshotRetainsCalculatedAmountAndPolicyVersion() {
        TaxBreakdown calculated = new TaxBreakdown(
            List.of(new TaxLineResult("L-1", 10_000L)),
            10_000L,
            "VAT-2026-A"
        );

        InvoiceTaxSnapshot snapshot =
            InvoiceTaxSnapshot.from(calculated);

        assertEquals(10_000L, snapshot.totalTaxVnd());
        assertEquals("VAT-2026-A", snapshot.policyVersion());
    }
}
```

Trong hệ thống thật, cần test serialization/database round trip để chứng minh snapshot vẫn giữ nguyên sau khi lưu và đọc lại.

### 13.4. Test reporting không gọi lại policy

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.List;
import org.junit.jupiter.api.Test;

class TaxReportServiceTest {
    @Test
    void aggregatesStoredTaxSnapshots() {
        TaxReportService report = new TaxReportService();

        long total = report.totalTaxForInvoices(
            List.of(
                new InvoiceTaxSnapshot(
                    List.of(new TaxLineResult("A", 10_000L)),
                    10_000L,
                    "VAT-2026-A"
                ),
                new InvoiceTaxSnapshot(
                    List.of(new TaxLineResult("B", 5_000L)),
                    5_000L,
                    "VAT-2026-A"
                )
            )
        );

        assertEquals(15_000L, total);
    }
}
```

Reporting không nhận TaxPolicy, nên không thể vô tình tính lại theo policy hiện tại qua API của service này. Một hệ thống thực vẫn cần kiểm tra query và mapping dữ liệu không lấy nhầm cột base để tự tính lại.

### 13.5. Test refund dùng số thuế gốc

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class RefundTaxAllocatorTest {
    private final RefundTaxAllocator allocator =
        new RefundTaxAllocator();

    @Test
    void allocatesFromOriginalRecordedLineTax() {
        assertEquals(
            5_000L,
            allocator.taxToRefund(10_000L, 1, 2)
        );
    }

    @Test
    void rejectsRefundOutsideOriginalQuantity() {
        assertThrows(
            IllegalArgumentException.class,
            () -> allocator.taxToRefund(10_000L, 3, 2)
        );
    }
}
```

Đây là ví dụ phân bổ đơn giản; test thực phải bao phủ nhiều lần hoàn từng phần, số lượng đã hoàn tích lũy, rounding remainder và các điều kiện theo chính sách kế toán.

## 14. Test kiến trúc và hướng phụ thuộc

Unit test kiểm tra kết quả của method. Để giảm Shotgun Surgery ở cấp mô-đun, cần bảo vệ **hướng phụ thuộc và nơi sở hữu**.

Một số điều có thể kiểm tra bằng architecture test hoặc module build rules:

- tax-policy không import checkout, invoice, reporting hoặc refund.
- Các module tiêu thụ chỉ phụ thuộc API công khai của tax-policy, không truy cập package internal.
- reporting đọc snapshot đã lưu, không gọi TaxPolicy để tính lại hóa đơn cũ.
- refund nhận dữ liệu thuế từ invoice gốc và policy phân bổ hoàn, không tự sao chép VAT.
- Không có vòng phụ thuộc giữa các module.
- Composition root là nơi lắp implementation và snapshot policy.
- Không cho module khác sửa trực tiếp trạng thái cấu hình nội bộ của tax policy.

Ví dụ quy tắc kiến trúc diễn đạt bằng lời:

```text
tax-policy -> chỉ phụ thuộc Java platform và các kiểu input/output của chính nó
checkout   -> có thể phụ thuộc tax-policy API
invoice    -> có thể lưu TaxBreakdown
reporting  -> phụ thuộc invoice snapshot/read model
refund     -> phụ thuộc dữ liệu invoice gốc và refund policy
tax-policy -X-> checkout / invoice / reporting / refund
```

Đây là mô tả hướng phụ thuộc, không phải cú pháp build file. Có thể thực thi bằng Java module system, Gradle module dependency, package visibility hoặc architecture test tùy dự án.

## 15. Kiểm chứng trước/sau bằng lịch sử thay đổi

Một thay đổi VAT là cơ hội kiểm tra liệu ranh giới mới có giảm điểm sửa hay không.

### 15.1. Trước refactoring

Tìm trong lịch sử:

- Mỗi lần đổi thuế suất có sửa cả checkout, invoice và report không?
- Có commit quên một calculator khiến số liệu lệch không?
- Refund có từng dùng thuế suất hiện tại để tính giao dịch cũ không?
- Các nhóm có copy công thức vì không biết module nào sở hữu không?
- Một lần sửa rounding có làm thay đổi test ở nhiều module vì mỗi nơi có expected riêng không?

### 15.2. Sau refactoring

Kịch bản thay đổi cùng một policy:

- Sửa rounding trong StandardVatPolicy.
- Cập nhật test policy cho boundary.
- Consumer contract tests xác nhận họ nhận đúng TaxBreakdown.
- Reporting và refund tiếp tục dùng snapshot đã lưu.
- Chỉ cập nhật schema/version hoặc tài liệu consumer nếu hợp đồng public thực sự đổi.

**Không kỳ vọng mọi lần thay đổi chỉ sửa một file.** Nếu một contract thay đổi, các consumer và test của contract có thể phải cập nhật. Mục tiêu là **một bản quy tắc có owner**, không phải triệt tiêu mọi thay đổi liên mô-đun.

### 15.3. So sánh ma trận

| Thay đổi | Trước | Sau |
| --- | --- | --- |
| Thay rounding VAT cho giao dịch mới | Sửa calculator checkout, invoice, report, refund | Sửa policy và test policy; kiểm tra contract consumer |
| Thay cách ghi snapshot | Nhiều module tự map trường | Invoice sở hữu persistence contract; consumer đọc snapshot |
| Report kỳ lịch sử | Có thể tính lại bằng rate hiện tại | Tổng hợp giá trị đã chốt |
| Refund từng phần | Có thể áp công thức VAT mới | Phân bổ từ số thuế của invoice gốc |
| Thêm nhóm thuế mới | Nhiều if/else rải rác | Policy owner thêm quy tắc; cập nhật contract/tests |
| Thay schema API công khai | Các consumer liên quan cần cập nhật | Vẫn cần cập nhật contract consumer, đây là fan-out hợp lý |

## 16. Chỉ số giúp phát hiện và theo dõi

Chỉ số hỗ trợ ưu tiên điều tra. Không dùng chúng như ngưỡng tự động quyết định refactor.

| Chỉ số/tín hiệu | Cách quan sát | Giới hạn |
| --- | --- | --- |
| **Change fan-out** | Số mô-đun/file cần sửa cho một yêu cầu cùng quy tắc | Một yêu cầu cross-cutting hợp lý vẫn chạm nhiều module |
| **Co-change frequency** | Các file thường cùng xuất hiện trong commit/PR | Commit có thể gộp nhiều yêu cầu độc lập |
| **Rule duplication count** | Số bản sao predicate/công thức/mapping | Cùng cú pháp không luôn là cùng chính sách |
| **Change propagation depth** | Số tầng caller phải cập nhật khi API nội bộ đổi | Một API public có thể chủ đích yêu cầu migration |
| **Divergent behavior defects** | Bug do module dùng quy tắc khác nhau | Cần phân loại nguyên nhân và dữ liệu |
| **Number of owners** | Số nhóm tự sửa cùng một quyết định | Nhiều nhóm cùng đóng góp không tự là vấn đề |
| **Module coupling** | Import, dependency, package access, cycle | Đếm dependency không nói rõ ngữ nghĩa |
| **Test duplication** | Cùng một quy tắc được test/cài lại ở nhiều nơi | Contract test ở nhiều consumer vẫn có giá trị |
| **Lead time for policy change** | Thời gian từ yêu cầu đến triển khai đúng tất cả nơi | Bị ảnh hưởng bởi review, release và phê duyệt |
| **Regression rate** | Lỗi phát sinh sau thay đổi quy tắc | Cần liên hệ với nguyên nhân thực tế |
| **Snapshot/version coverage** | Giao dịch có lưu phiên bản policy đã dùng không | Không thay thế kiểm tra tính đúng của policy |
| **Dependency direction violations** | Module nội bộ import implementation của consumer | Cần xét ngoại lệ framework có chủ đích |

### 16.1. Ví dụ đọc chỉ số

Giả sử trong sáu lần thay đổi chính sách thuế gần nhất:

- Bốn lần phải sửa ba hoặc bốn module vì cùng công thức bị sao chép.
- Hai lần reporting có logic khác checkout.
- Một lỗi production xuất hiện do refund dùng tỷ lệ hiện tại thay cho snapshot gốc.

Đây là bằng chứng đáng điều tra. Nhưng nếu một thay đổi khác cần sửa tax policy, invoice schema, event consumer và báo cáo vì **một field mới được thêm vào hợp đồng dữ liệu**, đó có thể là fan-out hợp lý.

Không nên báo cáo đơn giản rằng “trước 4 module, sau 1 module” nếu không tính các consumer/test cần cập nhật để bảo vệ contract.

## 17. Những rủi ro khi gom logic về một module

### 17.1. Shared module trở thành nơi tập trung mọi thứ

Một module common có thể phát triển thành nơi chứa mọi hàm mà các nhóm không biết đặt ở đâu. Nó làm giảm số bản sao nhưng tăng:

- Dependency từ nhiều module vào một module lớn.
- Số nhóm cùng thay đổi một API.
- Rủi ro breaking change lan rộng.
- Khó phân quyền ownership.
- Khả năng hình thành vòng phụ thuộc hoặc release bottleneck.

**Tập trung một quyết định vào owner đúng** khác với tập trung mọi helper vào một thư viện chung.

### 17.2. Hai bounded context không thực sự dùng cùng quy tắc

Checkout dự kiến thuế theo báo giá; invoice chốt theo luật tại thời điểm xuất; reporting phục vụ kế toán; refund tuân theo quy tắc hoàn. Nếu mỗi context có định nghĩa base, thời điểm hoặc làm tròn khác nhau, một policy duy nhất có thể làm sai ngữ nghĩa.

Khi ấy có thể chia sẻ:

- Một value object biểu diễn số tiền/thuế suất.
- Một thư viện tính toán thuần nếu semantics thực sự giống.
- Một hợp đồng event/snapshot.

Nhưng **giữ các policy riêng** nếu trách nhiệm và luật khác nhau.

### 17.3. Module policy gọi ngược repository của consumer

Nếu tax-policy cần truy vấn InvoiceRepository hoặc CheckoutRepository, hướng phụ thuộc đã bị đảo. Thay vì policy nhận dữ liệu cần thiết, nó tự biết các module tiêu thụ.

Hãy đưa input rõ vào policy hoặc đặt orchestration ở application service phù hợp. Không để domain policy trở thành service locator.

### 17.4. Remote service không tự động tốt hơn module nội bộ

Tách tax-policy thành microservice có thể tạo network latency, timeout, retry, versioning, availability và transaction complexity. Nếu chỉ cần một owner trong modular monolith, **module nội bộ có API rõ** có thể đủ.

Tách deployment khi có lý do vận hành, ownership, scaling hoặc boundary độc lập đã được chứng minh.

### 17.5. Dữ liệu lịch sử bị tính lại

Nếu chỉ di chuyển công thức nhưng không lưu phiên bản và số thuế đã chốt, thay đổi policy có thể làm lịch sử khác đi.

Cần bảo vệ:

- Snapshot số thuế theo dòng.
- Tổng thuế đã chốt.
- Phiên bản policy và thời điểm áp dụng.
- Liên kết tới giao dịch/hóa đơn gốc.
- Quy trình điều chỉnh có audit nếu cần tái tính.

### 17.6. Transaction và concurrency

Tính thuế có thể là hàm thuần, nhưng việc **chốt hóa đơn** và lưu snapshot là thao tác có trạng thái.

Cần kiểm tra:

- Snapshot và hóa đơn được ghi trong cùng transaction thích hợp không?
- Cấu hình policy có thể đổi giữa lúc báo giá và lúc chốt không?
- Có giữ đúng phiên bản đã báo giá không?
- Hai request đồng thời có thể ghi hai snapshot khác nhau không?
- Event được phát trước hay sau commit?
- Retry có thể tạo hai invoice hoặc hai lần điều chỉnh không?

Không coi một method gọi TaxPolicy.calculate() là bảo đảm giao dịch đã nhất quán.

### 17.7. Thay đổi API của module chung có thể làm fan-out mới

Nếu TaxPolicy public API thay đổi thường xuyên, mọi consumer lại phải cập nhật. Cần thiết kế hợp đồng đủ ổn định, dùng kiểu có nghĩa, quản lý version và không xuất chi tiết nội bộ không cần thiết.

**Một module trung tâm vẫn có thể gây Shotgun Surgery** nếu mỗi thay đổi nhỏ của nó buộc nhiều consumer thay chữ ký hoặc phụ thuộc vào implementation.

## 18. Kỹ thuật refactoring theo nguyên nhân

| Nguyên nhân đã kiểm chứng | Kỹ thuật có thể chọn | Điều cần tránh |
| --- | --- | --- |
| Cùng một quy tắc bị copy ở nhiều service | **Extract Class / Extract Policy** | Chuyển vào common không có owner |
| Hành vi thuộc dữ liệu của một domain object | **Move Method** | Đưa policy liên module hoặc I/O vào entity |
| Một nhóm rule có vòng đời/owner độc lập | **Extract Module** | Tạo module chỉ để gom code mà không có contract |
| Nhiều tham số luôn đi cùng nhau | **Introduce Parameter Object** | Object chỉ bọc primitive mà không có ý nghĩa |
| Các caller phụ thuộc implementation cụ thể | **Extract Interface / Dependency Inversion** | Tạo abstraction dự phòng không có nhu cầu |
| Nhiều điều kiện chọn chính sách | **Replace Conditional with Polymorphism / Strategy** | Xây hierarchy phức tạp cho vài nhánh đơn giản |
| Các module chỉ cần snapshot đã chốt | **Persisted Read Model / Snapshot** | Gọi policy hiện tại để tính lại lịch sử |
| Hai context có quy tắc khác nhau | **Giữ policy riêng, chia sẻ contract/value type** | Gộp logic chỉ vì tên và công thức giống |
| Thay đổi chỉ là đổi tên/định dạng ở một boundary | **Adapter / Anti-Corruption Layer** | Để schema ngoài rò vào domain |
| Nhiều caller cùng gọi một chuỗi điều phối | **Extract Application Service** | Đưa mọi nghiệp vụ vào một facade khổng lồ |
| Chỉ có một bản sao và không có rủi ro thực | **Giữ nguyên** | Refactor không có lợi ích đo được |

### 18.1. Không nhất thiết cần Strategy

Nếu chỉ có một policy và một công thức ngắn, một class cụ thể hoặc hàm thuần có thể đủ. Interface/Strategy có ích khi có biến thể thực, boundary kiểm thử hoặc implementation có thể thay thế theo cấu hình.

### 18.2. Không phải mọi duplicated code đều nên gom

Hai đoạn cùng 10% nhưng một bên tính VAT cho giao dịch hiện tại, bên kia tính khoản hoàn dựa trên snapshot hóa đơn, có thể chỉ giống cú pháp. Nếu gom chúng thành một method không rõ thời điểm và semantics, lỗi nghiệp vụ dễ tăng.

### 18.3. Module owner phải gần với lý do thay đổi

Nếu quy tắc thuế thay đổi vì pháp lý, owner phù hợp cần có quyền cập nhật policy và phát hành phiên bản. Nếu quy tắc chỉ là logic trình bày, có thể thuộc renderer/reporting. Chọn module theo **lý do thay đổi**, không theo vị trí code đang được gọi.

## 19. Lộ trình refactoring an toàn

1. **Khoanh một thay đổi đại diện.** Ví dụ thay rounding VAT, không gom mọi loại thuế và workflow cùng lúc.
2. **Lập bản đồ các bản sao.** Tìm công thức, predicate, literal, cấu hình và caller liên quan.
3. **Phân loại ngữ nghĩa.** Xác nhận các bản sao thật sự cùng quy tắc, cùng base, cùng thời điểm và cùng rounding.
4. **Xác định owner.** Ai có thẩm quyền phát hành policy? Dữ liệu nào thuộc module nào?
5. **Ghi characterization tests.** Bảo vệ kết quả hiện tại và ghi nhận các khác biệt đang tồn tại.
6. **Thiết kế public contract nhỏ.** Dùng input/output có kiểu, đơn vị và version rõ.
7. **Trích policy vào module owner.** Không để module mới phụ thuộc ngược vào consumer.
8. **Chuyển một consumer trước.** So sánh kết quả cũ/mới và quan sát log.
9. **Chuyển các consumer tính mới.** Checkout và invoice creation dùng policy theo snapshot/version đã chọn.
10. **Giữ dữ liệu lịch sử.** Reporting và refund đọc snapshot đã chốt; không tự tính lại theo policy mới.
11. **Kiểm tra dependency graph.** Không cycle, không import internal package, không bypass owner.
12. **Triển khai theo lộ trình tương thích.** Nếu API hoặc dữ liệu đã công bố, dùng version/adapter/migration phù hợp.
13. **Đo lại fan-out và lỗi.** So sánh số bản sao, số module phải sửa cho một thay đổi cùng quy tắc, bug và thời gian triển khai.
14. **Dừng khi lợi ích đủ rõ.** Không tiếp tục tách class/module nếu chỉ tăng tầng điều hướng.

### Sơ đồ quyết định

```mermaid
flowchart TD
    A["Một yêu cầu phải sửa nhiều vị trí"] --> B{"Các vị trí cùng thực thi một quyết định?"}
    B -->|"Không"| C["Fan-out có thể hợp lý; giữ boundary độc lập"]
    B -->|"Chưa rõ"| D["Đọc caller, rule, test, lịch sử và dữ liệu"]
    D --> B
    B -->|"Có"| E{"Có owner nghiệp vụ phù hợp?"}
    E -->|"Không"| F["Xác định trách nhiệm hoặc giữ riêng theo context"]
    E -->|"Có"| G["Trích policy/contract về owner"]
    G --> H["Chuyển consumer từng bước và giữ snapshot"]
    F --> I["Test hành vi và hướng phụ thuộc"]
    C --> I
    H --> I
    I --> J{"Rule không còn bị sao chép và contract vẫn đúng?"}
    J -->|"Có"| K["Đo fan-out, ghi điểm dừng"]
    J -->|"Không"| L["Xem lại ranh giới, semantics và migration"]
```

Sơ đồ không yêu cầu mọi nhánh phải đi đến một module dùng chung. Nếu các context có chính sách khác nhau, giữ riêng có thể là thiết kế đúng.

## 20. Quan hệ với các code smell khác

| Code smell | Quan hệ với Shotgun Surgery |
| --- | --- |
| **Duplicate Code** | Một quy tắc bị sao chép ở nhiều module khiến thay đổi phải cập nhật nhiều bản |
| **Feature Envy / Misplaced Behavior** | Module tự đọc dữ liệu và thực hiện quyết định thuộc module khác |
| **Inappropriate Intimacy** | Module phụ thuộc vào field hoặc cấu trúc nội bộ của module khác |
| **Parallel Inheritance Hierarchies** | Thêm một biến thể buộc thêm các lớp tương ứng ở nhiều hierarchy |
| **Repeated Conditionals** | Cùng điều kiện được viết lại ở controller, service, worker và report |
| **Large Class** | Một module trung tâm nhận quá nhiều rule sau khi gom cơ học |
| **Middle Man** | Một lớp forwarding mới có thể được tạo ra mà không bảo vệ hợp đồng |
| **Long Method** | Một workflow trở thành nơi điều phối mọi quy tắc phân tán |
| **Primitive Obsession** | Mã trạng thái, tỷ lệ, đơn vị và ID bị truyền dưới dạng primitive không rõ nghĩa |
| **Data Clumps** | Các tham số policy/version/amount luôn đi cùng nhau nhưng chưa thành input có ý nghĩa |
| **Global Data / Mutable Data** | Cấu hình chung bị sửa từ nhiều nơi, làm kết quả không nhất quán |
| **Premature Generalization** | Tạo framework hoặc module chung quá rộng trước khi có nhu cầu |
| **Dead and Redundant Code** | Sau khi tập trung policy, các calculator cũ có thể trở thành đường code không còn dùng |

Refactor đúng nguyên nhân có thể giảm nhiều smell cùng lúc. Nhưng nếu gom logic thành một TaxManager biết mọi thứ, ta chỉ chuyển Shotgun Surgery thành Large Class và Inappropriate Intimacy.

## 21. Những ngộ nhận thường gặp

1. **“Một yêu cầu chạm nhiều module là Shotgun Surgery.”** Một contract hoặc tính năng cross-cutting có thể cần fan-out hợp lý.
2. **“Mọi công thức giống nhau phải nằm trong một module.”** Phải xác nhận cùng ngữ nghĩa, owner, thời điểm và luật.
3. **“Tạo common module là đã giải quyết.”** Shared module không có owner có thể trở thành điểm coupling mới.
4. **“Reporting nên gọi policy hiện tại để dữ liệu luôn mới.”** Báo cáo lịch sử thường cần số đã chốt tại thời điểm giao dịch.
5. **“Refund có thể tính lại thuế từ tỷ lệ hiện tại.”** Phải dựa trên snapshot gốc và quy tắc hoàn tiền.
6. **“Gom policy có nghĩa mọi module phải phụ thuộc implementation.”** Consumer nên phụ thuộc hợp đồng phù hợp, không import internal class.
7. **“Một module owner phải chứa toàn bộ workflow.”** Owner quy tắc không đồng nghĩa owner persistence, HTTP, transaction và presentation.
8. **“Co-change cao chứng minh code bị trùng.”** Cần xem nội dung và lý do thay đổi.
9. **“Một test policy xanh chứng minh mọi consumer đã chuyển.”** Cần contract/integration và kiểm tra dependency wiring.
10. **“Tách thành microservice sẽ giảm coupling.”** Có thể tăng network, timeout, retry và version coupling.
11. **“Càng ít module thay đổi càng tốt.”** Có thể tạo module khổng lồ hoặc vi phạm bounded context.
12. **“Cùng tên TaxPolicy nghĩa là cùng chính sách.”** Cần định nghĩa base, thời điểm hiệu lực, rounding và đối tượng chịu thuế.
13. **“Chỉ cần đổi công thức trong một nơi.”** Cần kiểm tra snapshot, migration, API và các caller hợp lệ.
14. **“Có thể xóa calculator cũ ngay khi thêm policy.”** Phải tìm caller, DI, reflection và dữ liệu cũ.
15. **“Đổi rounding chỉ là refactoring.”** Thay DOWN thành HALF_UP là thay đổi hành vi nghiệp vụ; cần yêu cầu và test riêng.
16. **“Snapshot có version là đủ.”** Cần lưu cả kết quả đã chốt và quy tắc đọc/đối soát.
17. **“Một interface dùng chung giải quyết mọi khác biệt.”** Các bounded context có thể cần policy riêng và adapter.
18. **“Đưa mọi conditional vào Strategy sẽ tốt hơn.”** Switch nhỏ và ổn định có thể rõ hơn hierarchy.
19. **“Thay đổi nhiều file trong một PR luôn xấu.”** Một migration có kiểm soát có thể cần cập nhật consumer và test.
20. **“Số LOC giảm chứng minh đã giảm Shotgun Surgery.”** Cần xem fan-out thay đổi và ownership.
21. **“Module owner có thể gọi ngược mọi repository để tự lấy dữ liệu.”** Điều đó tạo dependency ngược; nên nhận input rõ hoặc đặt orchestration ở application service.
22. **“Mọi dữ liệu đều cần tính lại từ nguồn hiện tại.”** Giao dịch đã chốt thường phải giữ snapshot lịch sử.
23. **“Không có bug nghĩa là không có smell.”** Smell là tín hiệu rủi ro; mức ưu tiên còn tùy tác động và chi phí.
24. **“Tách module là mục tiêu.”** Mục tiêu là ranh giới trách nhiệm rõ và thay đổi an toàn.

## 22. Bài tập vận dụng

### Tình huống A — Công thức VAT lặp lại

Checkout, invoice và report có cùng điều kiện STANDARD/EXEMPT và cùng công thức VAT.

Câu hỏi:

1. Những bằng chứng nào cho thấy đây là cùng một rule?
2. Module nào có thẩm quyền sở hữu chính sách?
3. Reporting nên tính lại hay đọc snapshot?
4. Test nào bảo vệ rounding và phiên bản policy?
5. Nếu các module thuộc hai quốc gia với luật khác nhau, có nên dùng một policy implementation không?

**Gợi ý:** đừng bắt đầu từ câu hỏi “đưa method vào class nào”; bắt đầu từ owner, semantics và thời điểm hiệu lực.

### Tình huống B — Một thay đổi API phải sửa nhiều module

Một event OrderPaid thêm field paymentMethod. Producer, ba consumer, schema registry và tài liệu cùng cập nhật.

Câu hỏi:

1. Đây có phải Shotgun Surgery không?
2. Những consumer có logic giống nhau hay chỉ cùng đọc một contract?
3. Có thể dùng schema version hoặc adapter để giảm migration không?
4. Những test compatibility nào cần có?
5. Fan-out nào là chi phí hợp lý của một thay đổi contract?

**Gợi ý:** phân biệt thay đổi một contract chung với bản sao một quyết định nghiệp vụ.

### Tình huống C — Quy tắc trạng thái đơn bị lặp

Controller, batch job và message consumer đều kiểm tra trạng thái PAID trước khi cho phép giao hàng.

Câu hỏi:

1. Đây có phải cùng một bất biến không?
2. Ai sở hữu transition và điều kiện hợp lệ?
3. Có thể tạo method markReadyForShipment hoặc domain policy nào?
4. Các caller có cần quyền khác nhau không?
5. Test nào chứng minh không còn đường cập nhật trạng thái bỏ qua bất biến?

### Tình huống D — Module common phình to

Một shared-utils module chứa VAT, phí giao hàng, format tiền, kiểm tra quyền và mapping trạng thái.

Câu hỏi:

1. Những rule nào cùng một owner, những rule nào khác trách nhiệm?
2. shared-utils có tạo dependency một chiều hay tất cả module phụ thuộc vào nó?
3. Có thể tách domain policy, presentation formatter và authorization boundary không?
4. Làm sao chuyển caller mà không tạo cycle?
5. Chỉ số nào cho thấy module chung đang thành bottleneck?

### Tình huống E — Lịch sử hóa đơn đổi theo policy mới

Hóa đơn năm trước lưu taxable base nhưng không lưu tax amount hoặc policy version. Sau khi đổi VAT, báo cáo cũ cho ra số khác.

Câu hỏi:

1. Đây là vấn đề duplicate rule, thiếu snapshot hay cả hai?
2. Có thể tái lập kết quả cũ từ dữ liệu hiện có không?
3. Cần migration hoặc audit nào trước khi thay policy?
4. Có được âm thầm ghi lại invoice cũ không?
5. Test nào chứng minh báo cáo lịch sử giữ nguyên sau khi policy hiện tại thay đổi?

### Tình huống F — Hai context có cùng công thức nhưng khác nghĩa

Checkout dùng VAT dự kiến để hiển thị báo giá; invoice dùng VAT chốt theo ngày phát hành. Cả hai đang nhân base với 10%.

Câu hỏi:

1. Hai phép tính có thực sự cùng policy không?
2. Có khác thời điểm chọn rate và rounding không?
3. Có thể chia sẻ helper số học nhưng giữ policy riêng không?
4. Owner nào phát hành snapshot cho invoice?
5. Điều gì có thể sai nếu gộp hai context vào một service?

### Bài tập tổng hợp — Hồ sơ chẩn đoán Shotgun Surgery

Chọn một thay đổi nghiệp vụ trong một hệ thống giả định và hoàn thành bảng:

| Nội dung | Bằng chứng cần ghi |
| --- | --- |
| Yêu cầu thay đổi | Một quy tắc, quyết định hoặc contract cụ thể |
| Các điểm phải sửa | Module, class, method, config, test, schema |
| Quy tắc bị phân tán | Công thức, predicate, mapping hoặc state transition |
| Owner hiện tại | Ai có quyền và trách nhiệm duy trì rule? |
| Caller bị ảnh hưởng | API, job, event consumer, report, persistence |
| Fan-out hợp lý | Những module cần đổi vì contract/role riêng |
| Fan-out nghi vấn | Những nơi chỉ sao chép cùng một quyết định |
| Lịch sử | Co-change, bug bỏ sót, thời gian triển khai |
| Phản chứng | Bounded context, snapshot, framework, API public |
| Đề xuất | Move Method, Extract Policy/Module, Adapter hoặc giữ riêng |
| Test | Characterization, contract, integration, architecture |
| Dữ liệu lịch sử | Snapshot, version, migration, audit |
| Điểm dừng | Owner rõ, rule không bị sao chép, consumer giữ contract |

Kết luận bằng một trong các lựa chọn: **SHOTGUN SURGERY ĐÃ ĐƯỢC XÁC NHẬN / FAN-OUT HỢP LÝ / CẦN TÁCH CONTEXT / CHƯA ĐỦ BẰNG CHỨNG**. Nêu rõ ít nhất một rủi ro nếu gom quá mức và một rủi ro nếu tiếp tục giữ các bản sao.

## Ghi nhớ

**Shotgun Surgery không đơn giản là một yêu cầu làm thay đổi nhiều file; nó là dấu hiệu một quyết định đang bị phân tán qua nhiều nơi và mỗi lần đổi phải cập nhật các bản sao cùng trách nhiệm.** Hãy lập bản đồ từ yêu cầu đến rule, owner, caller và dữ liệu; xác nhận ngữ nghĩa có thật sự giống nhau; rồi điều chỉnh ranh giới mô-đun để **một policy có owner rõ, consumer phụ thuộc qua hợp đồng và dữ liệu lịch sử được giữ đúng**. Dùng test, lịch sử thay đổi, co-change và fan-out để kiểm chứng. Đừng gom các bounded context khác nhau vào một common module, và cũng đừng ép mọi thay đổi cross-cutting chỉ chạm một nơi. Mục tiêu là **giảm điểm phải sửa do trùng lặp, không làm mất những ranh giới cần thiết**.
