# Quản lý defect, mức độ ảnh hưởng và điều kiện nghiệm thu lại

## 1. Mục tiêu và phạm vi

Trong một dự án SAP, câu **“đã sửa lỗi”** không tương đương **“nghiệp vụ đã được nghiệm thu”**. Một cấu hình tài khoản có thể đã được transport, nhưng chứng từ mới chưa được tái tạo để kiểm tra; một hóa đơn có thể được ghi sổ đúng nhưng quyền duyệt thanh toán vẫn sai; hoặc kết quả test đã chuyển sang *Passed* dù không có bằng chứng đối chiếu chứng từ FI. Nếu không theo dõi từng defect và điều kiện đóng rõ ràng, lỗi dễ tái xuất hiện ở lần triển khai sau.

Bài thuộc chương **Kiểm thử nghiệp vụ** của module `SAP_FUNCTIONAL`, nơi người học cấu hình và kiểm chứng các quy trình tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics; đối chiếu dữ liệu chủ, chứng từ và bút toán liên phân hệ để xác định sai lệch. Mục tiêu sau bài:

1. Phân biệt **defect**, **test failure**, **incident**, **change request** và **gap nghiệp vụ** trong dự án SAP.
2. Tạo hồ sơ defect có thể **tái hiện** với bước thực hiện, expected/actual, dữ liệu đầu vào, chứng từ, tài khoản, kỳ và bằng chứng.
3. Xác định **severity (mức độ ảnh hưởng)** độc lập với **priority (thứ tự xử lý)**, mức độ rủi ro triển khai và phạm vi hệ thống ảnh hưởng.
4. Tổ chức triage, phân công, sửa lỗi, **retest**, **regression test** và quy trình reopen/deferral có kiểm soát.
5. Thiết lập **exit criteria/UAT sign-off** dựa trên mức rủi ro và bằng chứng thực tế, không chỉ dựa vào số lượng ticket đã đóng.

Tên giao dịch như `ME23N`, `MIGO`, `MIRO`, `FB03` và `FBL1N` chỉ là ví dụ các chức năng có thể dùng để truy chứng từ. Giao diện SAP ERP, SAP S/4HANA và Fiori có thể khác; các trạng thái ticket, phân loại độ nghiêm trọng và chỉ số SLA trong bài là **quy ước đào tạo**, không phải giá trị mặc định bắt buộc của SAP hoặc công cụ quản lý test.

## 2. Ngôn ngữ chung giữa nghiệp vụ, QA và IT

| Thuật ngữ | Định nghĩa làm việc | Ví dụ |
|---|---|---|
| **Test case** | Kịch bản xác định tiền điều kiện, bước, dữ liệu, kết quả mong đợi và chứng cứ | Sau GR 60 EA, hóa đơn 60 EA phải hạch toán đúng GR/IR |
| **Test execution / run** | Một lần chạy test case trong hệ thống, build, tenant, dữ liệu và user cụ thể | `TC-P2P-01`, run `RUN-20261112-01` |
| **Test failure** | Actual khác expected hoặc không thể hoàn thành bước kiểm theo điều kiện đã duyệt | IR post nhưng GR/IR vào tài khoản sai |
| **Defect** | Sai khác đã được triage xác nhận là không đáp ứng yêu cầu/baseline được phê duyệt | Mapping account determination sai làm GR/IR không khớp |
| **Incident** | Sự cố xảy ra trong vận hành, có thể gây gián đoạn dịch vụ; có thể liên kết defect | Một invoice production bị block bất thường cần xử lý ngay |
| **Change request (CR)** | Đề nghị thay đổi chức năng hoặc quy tắc đã duyệt, không mặc nhiên là lỗi | Business muốn thêm bước duyệt invoice mới chưa có trong scope |
| **Configuration/master-data issue** | Nguồn gây defect có thể ở cấu hình hoặc dữ liệu chủ | Sai OBYC/account determination hoặc vendor master |
| **Defect severity** | Mức hậu quả nếu lỗi xảy ra, xét tài chính, kiểm soát, vận hành, dữ liệu, phạm vi | Sai tài khoản GR/IR ảnh hưởng khóa sổ |
| **Defect priority** | Mức gấp của việc xử lý theo thời điểm, phụ thuộc rủi ro, deadline và workaround | Lỗi cần sửa trước dry run cuối tuần |
| **Retest** | Chạy lại case đã thất bại trên build đã fix để xác nhận **đúng lỗi đó** được xử lý | Post lại GR/IR trên build mới để kiểm G/L |
| **Regression test** | Chạy các case lân cận để xác nhận fix không làm hỏng luồng đang đúng | Kiểm cả invoice khác plant, reversal, price variance |
| **UAT sign-off** | Phê duyệt nghiệp vụ theo điều kiện và thẩm quyền đã thống nhất | Process owner chấp nhận bộ test và residual risk |

**Không phải mọi kết quả test thất bại đều là defect ứng dụng.** Test data sai, người dùng không có role do setup UAT thiếu, kỳ hạch toán chưa mở trong tenant test, hoặc expected result chưa được phê duyệt đều cần phân loại trước. Ngược lại, nếu chính **role design, posting-period control hoặc cấu hình bảo mật** đang kiểm thử không đáp ứng yêu cầu, chúng hoàn toàn có thể là defect.

### Phân biệt ba trạng thái dễ bị gộp

- **Failed:** đã thực hiện đủ bước cần thiết để có bằng chứng actual **khác expected**; mở defect hoặc giải thích thay đổi baseline.
- **Blocked:** chưa thể thực hiện đến assertion cần kiểm vì phụ thuộc chưa sẵn sàng (thiếu test data, transport chưa deploy, môi trường lỗi). Không đánh dấu *Passed* hoặc *Failed* khi chưa thu được bằng chứng cần thiết.
- **Passed:** tất cả điều kiện kiểm đã được xác minh bằng chứng trên **đúng build, cấu hình, dữ liệu và quyền**; không chỉ vì transaction báo *Document posted*.

## 3. Vòng đời defect và quyền quyết định

### 3.1. Luồng trạng thái đề xuất

```mermaid
flowchart TD
    A[Test failed có bằng chứng] --> B[New / Logged]
    B --> C[Triage: xác minh phạm vi, độ nghiêm trọng, trùng lặp]
    C -->|Defect hợp lệ| D[Assigned / Open]
    C -->|Không phải defect| E[Rejected hoặc Change Request có lý do]
    C -->|Trùng ticket| F[Duplicate liên kết ticket gốc]
    D --> G[In progress: root cause và fix]
    G --> H[Ready for Retest: fix đã deploy và có chứng cứ]
    H --> I{Retest có đạt không?}
    I -->|Không đạt| J[Reopened: đính kèm actual mới]
    J --> D
    I -->|Đạt| K[Retest Passed]
    K --> L{Regression / kiểm tác động đạt?}
    L -->|Không| M[Mở defect liên quan hoặc reopen theo quy trình]
    M --> D
    L -->|Đạt| N[Business review / closure approval]
    N --> O[Closed]
    C -->|Đề xuất trì hoãn| P[Deferred / risk acceptance có hạn]
```

Luồng trên là **quy trình mẫu**. Một công cụ có thể đặt tên `Resolved`, `Fixed`, `To Test`, `Verified`, `Done` hoặc `Closed` khác nhau. Điều quan trọng là **trạng thái phải phản ánh đúng bằng chứng**. Ví dụ:

- **Ready for Retest** chỉ có nghĩa fix đã sẵn sàng trong **đúng hệ thống test** và người kiểm thử đã được thông báo; chưa thể đóng ticket.
- **Retest Passed** không tự chứng minh đã regression hoặc UAT sign-off.
- **Deferred** không phải `Closed`: cần mã phê duyệt rủi ro, release bị ảnh hưởng, hạn xử lý, workaround và người chấp nhận.
- **Duplicate** phải liên kết ticket gốc đang được xử lý; không đếm cả hai như hai lỗi độc lập khi báo cáo burn-down.

### 3.2. Phân vai và điểm giao trách nhiệm

| Vai trò | Trách nhiệm chính | Không được tự ý làm |
|---|---|---|
| Business process owner | Xác nhận yêu cầu, hậu quả nghiệp vụ, điều kiện chấp nhận, residual risk/UAT | Đóng defect trọng yếu chỉ vì team IT đã deploy |
| QA/test lead | Chuẩn hóa chứng cứ, quản lý test coverage, triage, retest/regression plan và dashboard | Đổi status *Passed* khi test case còn bị chặn |
| SAP functional (FI/MM/SD/PP/CO) | Phân tích root cause, đối chiếu master data, chứng từ, config và hướng fix | Tạo manual journal hoặc sửa dữ liệu chỉ để che lệch UAT |
| ABAP/integration/Basis | Kiểm extension, interface, transport, job, log, build/tenant và lỗi kỹ thuật | Tự đổi kỳ, quyền hoặc nghiệp vụ mà không có approval |
| Data/security owner | Kiểm chất lượng master data, authorization và phân quyền | Mở quyền rộng cho mọi user để test đi qua |
| Release/change manager | Đưa fix đến môi trường đúng thứ tự, quản lý deployment/cutover/rollback | Đánh dấu deployment thành công là nghiệm thu nghiệp vụ |
| FI/Finance controller | Đối chiếu bút toán, kỳ, G/L, subledger, số dư và ảnh hưởng đóng sổ | Chấp nhận chênh FI chưa giải thích bằng một screenshot |

Tại tổ chức nhỏ, một người có thể làm nhiều vai trò nhưng cần phân biệt **người sửa** với **người xác nhận kết quả** ở các kiểm soát quan trọng. Không cần áp một cấu trúc RACI cố định cho mọi dự án, song quyền đóng/tạm hoãn defect phải được ghi rõ từ đầu.

## 4. Đánh giá severity, priority và rủi ro release

### 4.1. Thang severity mẫu

| Mức | Tên gọi trong bài | Tiêu chí minh họa | Ví dụ SAP |
|---|---|---|---|
| **S1** | Critical / Blocker | Rủi ro nghiêm trọng về kiểm soát, báo cáo tài chính, dữ liệu, tuân thủ, bảo mật hoặc nghiệp vụ lõi; không có biện pháp tạm chấp nhận được cho go-live | User không có quyền vẫn duyệt thanh toán; dữ liệu kế toán mất nhất quán diện rộng |
| **S2** | High / Major | Nghiệp vụ quan trọng chạy nhưng sai kết quả; có thể khóa sổ sai, gây sai G/L hoặc lệch MM–FI; workaround có kiểm soát có thể tồn tại | GR/IR bị post sang G/L khác, công nợ/tồn kho không đối chiếu |
| **S3** | Medium | Lỗi một chức năng/phạm vi giới hạn, không phá kiểm soát trọng yếu; workaround được phê duyệt và kiểm chứng | Bộ lọc báo cáo đơn vị không được lưu, cần chọn lại mỗi lần |
| **S4** | Low / Minor | Trình bày/nhãn/UX ít ảnh hưởng, không thay giá trị và không gây nhầm nghiệp vụ nghiêm trọng | Sai dấu cách/nhãn phụ ở màn hình test |

**Severity đánh giá hậu quả**, không lấy số giao dịch duy nhất làm tiêu chuẩn. Một defect chỉ xảy ra với một user nhưng làm lộ thông tin nhạy cảm vẫn có thể là S1. Một lỗi nhãn hiển thị tưởng S4 nhưng khiến người dùng chọn **sai tài khoản thanh toán** thì phải nâng cấp mức rủi ro. Đây là thang của bài tập; dự án có thể đặt tên/mức khác nếu được thống nhất.

### 4.2. Priority là quyết định lịch xử lý, không phải severity

| Priority | Cách dùng trong dự án mẫu | Ví dụ |
|---|---|---|
| **P0** | Cần xử lý/escalate ngay theo cơ chế khẩn | Rủi ro mất dữ liệu hoặc thanh toán trái phép ở luồng sắp go-live |
| **P1** | Phải xử lý trước mốc release/UAT sign-off cụ thể | GR/IR không khớp trên luồng mua hàng trọng yếu |
| **P2** | Xử lý trong sprint/release được lên kế hoạch, có mitigation | Filter phụ ảnh hưởng nhóm nhỏ nhưng còn workaround |
| **P3** | Backlog với người sở hữu và thời hạn đánh giá lại | Nhãn phụ chưa đúng thuật ngữ, không ảnh hưởng quyết định |

Severity và priority **không luôn cùng số**. Ví dụ defect giao diện S3 có thể được ưu tiên P1 trước buổi demo quan trọng, trong khi một lỗi S2 chỉ xuất hiện ở luồng chưa nằm trong phạm vi release hiện tại có thể được ưu tiên P2 **nếu business owner phê duyệt hoãn** và có kiểm soát ngăn ảnh hưởng. Tuy nhiên, không dùng priority thấp để che yêu cầu chặn release đã được quy định.

### 4.3. Ma trận ảnh hưởng cần ghi kèm ticket

Đánh giá tối thiểu theo các chiều sau:

1. **Phạm vi:** company code, plant, purchasing organization, sales organization, cost center, material, vendor/customer, user role, interface, loại chứng từ.
2. **Tài chính:** giá trị sai lệch, số lượng liên quan, VAT/tax, G/L, FI-CO, kho, kỳ kế toán, ảnh hưởng báo cáo.
3. **Tần suất và khả năng phát hiện:** xảy ra mọi giao dịch hay chỉ nhánh hiếm? Có reconciliation/validation chặn trước khi thanh toán/khóa sổ không?
4. **An toàn vận hành và compliance:** phân quyền, segregation of duties (SoD), luồng phê duyệt, dữ liệu nhạy cảm, lịch pháp lý.
5. **Workaround và thời hạn:** có cách tạm hợp lệ, có thể audit, có người duyệt, quy trình xử lý tồn đọng không? Mốc UAT, cutover, go-live, month-end close nào bị tác động?

**Đừng coi severity như một bài tính điểm cơ học.** Một risk score có thể hỗ trợ sắp xếp ticket nhưng vi phạm kiểm soát pháp lý/SoD có thể là *hard blocker* dù số giao dịch hoặc số tiền hiện quan sát thấp. Dùng risk committee/process owner xác nhận thay vì tự sửa điểm số để qua release.

## 5. Tình huống kiểm thử xuyên MM → FI: nhận hàng, hóa đơn và thanh toán

### 5.1. Fixture nghiệp vụ và baseline được duyệt

Doanh nghiệp giả định đã cấu hình luồng mua nguyên vật liệu có định giá và hóa đơn theo phần hàng nhận. Bộ dữ liệu chỉ để đào tạo, không phải một môi trường SAP thật:

| Thuộc tính | Dữ liệu kiểm thử |
|---|---|
| Client / môi trường | `QAS-100` — tenant UAT mô phỏng |
| Test build trước fix | `BUILD-UAT-01` |
| Company code / plant / storage location | `1000` / `P100` / `RM01` |
| Vendor | `SUP-010` |
| Material / đơn vị | `RM-BOLT-20` / `EA` |
| Purchase order / item | `4500096100` / `10` |
| PO quantity, unit price | **100 EA × 100.000 VND/EA** |
| Giá trị thuần PO | **10.000.000 VND** |
| Thuế đầu vào của bài | **10%**, giả định được khấu trừ; không phải khẳng định mức thuế pháp lý áp dụng cho hàng thật |
| GR và invoice | Nhận/invoice hai đợt **60 EA** và **40 EA**, đúng đơn giá |
| Stock đầu kỳ | **0 EA** tại location kiểm thử, không có giao dịch khác |
| Posting period | **11/2026**, kỳ mở trong sandbox; tất cả amount không có tỷ giá/chiết khấu/phí |
| G/L GR/IR **được duyệt trong case** | `191100` — cả GR credit và IR debit của dòng hàng theo quy tắc thiết kế này |
| G/L bị gán sai trong case defect | `191199` — tài khoản clearing khác, không được phép dùng cho invoice trên PO này |

**Giới hạn hạch toán:** mô hình dùng *valuated GR* với movement `101`, vật tư tồn kho, FI/AP và input VAT được hạch toán theo giả định. Trong SAP thực tế, account determination, valuation class, price control, GR-based invoice verification, tax code, tolerances và bank clearing có thể làm bút toán khác; khi phát hiện sai lệch phải so với **baseline đã ký duyệt cho tenant cụ thể**, không tự khẳng định mọi GR/IR đều phải dùng `191100`.

### 5.2. Kết quả kỳ vọng của luồng chuẩn

| Bước | Nghiệp vụ | Dự kiến kết quả chứng từ và FI |
|---|---|---|
| 1 | Tạo PO | Có PO 100 EA, net 10.000.000 VND; **chưa có bút toán inventory hoặc AP chỉ từ việc tạo PO** |
| 2 | GR1 `101`, 60 EA | Nợ Inventory **6.000.000** / Có GR/IR `191100` **6.000.000**; stock 60 EA |
| 3 | IR1, 60 EA | Nợ GR/IR `191100` **6.000.000** + Nợ Input VAT **600.000** / Có Vendor/AP **6.600.000** |
| 4 | Payment1 | Nợ Vendor/AP **6.600.000** / Có Bank hoặc bank clearing theo thiết kế **6.600.000** |
| 5 | GR2 `101`, 40 EA | Nợ Inventory **4.000.000** / Có GR/IR `191100` **4.000.000**; stock tăng tổng 100 EA |
| 6 | IR2, 40 EA | Nợ GR/IR `191100` **4.000.000** + Nợ Input VAT **400.000** / Có Vendor/AP **4.400.000** |
| 7 | Payment2 | Nợ Vendor/AP **4.400.000** / Có Bank/bank clearing **4.400.000** |

Khi chạy **từng phần**:

```text
Sau GR1:
  Stock = 60 EA; Inventory delta = 6.000.000 VND
  GR/IR 191100 = Có ròng 6.000.000 VND
  AP open = 0

Sau IR1, trước Payment1:
  Stock = 60 EA
  GR/IR 191100 = 0 cho phần đã match
  AP open = 6.600.000 VND

Sau Payment1:
  AP open = 0 nếu chứng từ được clear đúng invoice
```

Sau toàn bộ hai đợt, nếu không có giao dịch kho khác: stock **100 EA**, inventory tăng **10.000.000 VND**, input VAT **1.000.000 VND**, vendor invoiced **11.000.000 VND**, đã paid **11.000.000 VND**, AP open **0** và tổng net GR/IR `191100` **0**. Tài khoản bank clearing có thể cần đối chiếu bank statement riêng; **payment posted** không đồng nghĩa ngân hàng đã đối chiếu xong.

### 5.3. Bộ test case ở mức assertion

| Test ID | Điều kiện | Bước/điểm kiểm | Expected / bằng chứng |
|---|---|---|---|
| `TC-P2P-01` | PO hợp lệ, 0 stock | GR1 60 EA | Material doc `101`; FI Inventory Dr 6m, `191100` Cr 6m |
| `TC-P2P-02` | GR1 posted, chưa IR | IR1 60 EA | FI `191100` Dr 6m, Input VAT Dr 0,6m, AP Cr 6,6m; matched GR/IR 0 |
| `TC-P2P-03` | Invoice1 posted, chưa trả | Post payment/clear | Đúng vendor invoice; AP open 0, bank/bank clearing theo quy trình |
| `TC-P2P-04` | Đã qua các bước 1–3 | GR2 và IR2 40 EA | Inventory +4m, GR/IR offset 4m, AP +4,4m trước payment |
| `TC-P2P-NEG-01` | **Chỉ có GR 60 EA**, rule duyệt chặn invoice lệch vượt tolerance | Thử invoice 100 EA | Theo **baseline kiểm soát cụ thể của case**, invoice không được phép thanh toán trước xử lý; có trạng thái block/exception đúng |
| `TC-P2P-REG-01` | Fix account determination đã deploy | Reversal/return test trên dữ liệu mới | Chứng từ reversal/stock/FI và đối chiếu sau reversal đúng quy tắc được duyệt |

Đối với `TC-P2P-NEG-01`, SAP có thể cho phép **post** invoice nhưng **blocked for payment** tùy cấu hình; test phải xác minh điều kiện **không thể thanh toán khi chưa được giải quyết** chứ không khăng khăng invoice bắt buộc không được post. Thực hiện negative test **riêng biệt** với luồng chuẩn; dùng PO/GR/test data khác hoặc reset fixture được kiểm soát để tránh làm bẩn các assertion phía sau.

## 6. Defect D01 — FI cân nhưng GR/IR hạch toán sai tài khoản

### 6.1. Chênh lệch observed và business impact

**Ca D01 độc lập**: lấy lại baseline ở bước **sau GR1, trước IR1**. Trong `BUILD-UAT-01`, IR1 vẫn post được 60 EA với net 6.000.000 VND và VAT 600.000 VND, nhưng **debit GR/IR vào `191199`** thay vì `191100`.

| Sự kiện | G/L debit | G/L credit | Kết quả |
|---|---|---|---|
| GR1 đúng | Inventory 6.000.000 | GR/IR **`191100` 6.000.000** | Phát sinh Có trên 191100 |
| IR1 **thực tế sai** | **`191199` 6.000.000**; Input VAT 600.000 | Vendor/AP 6.600.000 | Invoice hạch toán cân nhưng sai clearing account |
| IR1 **kỳ vọng** | **`191100` 6.000.000**; Input VAT 600.000 | Vendor/AP 6.600.000 | Dòng Nợ khớp với Có của GR |

Số dư riêng do giao dịch mẫu gây ra:

```text
Expected:
  G/L 191100: Có 6.000.000 - Nợ 6.000.000 = 0
  G/L 191199: 0
  Vendor AP open: 6.600.000
  Stock: 60 EA

Actual:
  G/L 191100: Có ròng 6.000.000
  G/L 191199: Nợ ròng 6.000.000
  Vendor AP open: 6.600.000
  Stock: 60 EA

Sai lệch ròng giữa hai G/L = 0 nếu cộng gộp,
nhưng mỗi G/L riêng đều sai 6.000.000 VND.
```

**Điểm học:** một accounting document **cân Nợ/Có** hoặc cộng hai G/L ra net 0 **không chứng minh** GR/IR đã khớp theo account và PO item. Nếu `191199` được cấu hình hợp lệ cho một nhóm giao dịch khác trong thực tế, phải kiểm policy trước khi xác nhận D01 là defect; ở case này baseline quy định rõ phải dùng `191100`.

### 6.2. Hồ sơ defect minh họa có thể tái hiện

| Trường | Nội dung ví dụ |
|---|---|
| Defect ID / title | `DEF-P2P-001` — IR1 post Nợ sai tài khoản GR/IR 191199 |
| Test case / requirement | `TC-P2P-02` / `REQ-P2P-GL-01` |
| Environment / build | `QAS-100` / `BUILD-UAT-01` |
| Scope | Company code `1000`, plant `P100`, PO item `4500096100/10`, material `RM-BOLT-20` |
| Preconditions | GR1 60 EA post thành công trong 11/2026, chưa có IR/payment, tài khoản được duyệt `191100` |
| Steps | Mở invoice verification; chọn đúng PO/GR; nhập quantity 60 EA, net 6m, tax 0,6m; simulate rồi post; mở FI document và dòng G/L |
| Expected | Nợ `191100` 6m, Nợ Input VAT 0,6m, Có AP 6,6m; số dư `191100` của case bằng 0 |
| Actual | Nợ **`191199`** 6m, Nợ Input VAT 0,6m, Có AP 6,6m; `191100` dư Có 6m |
| Observed impact | Không đối chiếu GR/IR theo account; nguy cơ sai số dư và đối soát cuối kỳ |
| Initial severity / priority | **S2 / P1**, chờ triage xác nhận phạm vi |
| Attachments | PO history, GR material doc/FI doc, logistics invoice/FI doc, line-item G/L, source account-determination evidence, user/timestamp |
| Owner / next action | SAP MM/FI functional cùng FI controller kiểm account determination, valuation/config và làm fix |
| Exit check | Retest `TC-P2P-02` trên build đã deploy + regression theo mục 9; không còn dư sai tài khoản |

Mã document được sinh trong UAT **không nên viết cứng là một con số phải giống nhau sau fix**. Ở ticket thật, lưu **document number + fiscal year + company code + PO/item + system/client** từ lần chạy actual; khi retest tạo bản ghi mới phải bổ sung **bộ document IDs mới**. Không sửa chứng từ lịch sử chỉ để số ticket giống test run cũ.

### 6.3. Xác định root cause chứ không chỉ sửa symptom

Trước khi thay cấu hình, đối chiếu:

1. Tài khoản GR/IR trên GR và invoice: có cùng valuation grouping, chart of accounts, company code, plant, transaction key và account modifier cần thiết không?
2. PO/item, material valuation class, company code, tax code, invoice reference và loại hàng có đúng baseline?
3. Có **price difference, planned delivery cost, subsequent debit/credit hoặc invoice reversal** hợp lệ nào khiến FI sử dụng dòng clearing khác không?
4. Có user exit/BAdI/integration/custom posting logic thay đổi account hoặc bảng mapping chưa đồng bộ không?
5. Chỉ lỗi ở **một material/vendor/plant** hay ở nhiều loại chứng từ? Là defect cấu hình có ảnh hưởng rộng hay test data riêng bị sai?

Fix phải được duyệt trong **đúng đối tượng cấu hình/mã nguồn/dữ liệu chủ**, đi qua change/transport, có kế hoạch kiểm chứng và xử lý các chứng từ UAT cũ nếu cần. **Không post một journal bù thủ công trên production như giải pháp mặc định**, vì có thể che sai quy tắc account determination và khiến các chứng từ mới tiếp tục lỗi.

## 7. Defect D02 và D03 — Hai loại rủi ro khác nhau

### 7.1. D02: Negative control test không giữ invoice vượt số lượng nhận

**Ca D02 độc lập** với D01: quay lại trạng thái chỉ có **GR 60 EA**, chưa có IR nào. Bộ yêu cầu `REQ-P2P-TOL-01` **đã phê duyệt** rằng invoice **100 EA** vượt phần nhận phải được **block for payment hoặc giữ ở exception workflow** cho đến khi xử lý lệch số lượng; một user thông thường không có quyền release block.

Trong build kiểm thử, invoice 100 EA được post, **không có payment block**, và user không được ủy quyền có thể chọn nó trong payment run. Đây mới là **actual có căn cứ về kiểm soát sai**, không phải chỉ vì invoice 100 EA được phép post.

```text
PO ordered = 100 EA
Goods received = 60 EA
Supplier invoice attempted = 100 EA
Quantity variance = +40 EA
Net value vượt phần GR = 40 × 100.000 = 4.000.000 VND
Gross vượt phần GR với VAT 10% giả định = 4.400.000 VND
```

Triage cần kiểm `GR-based invoice verification` nếu dùng, tolerance settings, invoice verification/payment block rules, release authorization, trạng thái **posted/parked/blocked/open** và setup user. Đề xuất ban đầu **S1 hoặc S2 tùy phạm vi và khả năng thanh toán sai**, priority **P0/P1 theo deadline**. Nếu một kiểm soát độc lập thực sự ngăn payment và được nghiệm thu, severity có thể điều chỉnh trên bằng chứng; không chỉ giảm severity vì test mới xảy ra một lần.

**Không tiếp tục chạy thanh toán thực tế chỉ để chứng minh hệ thống sẽ chuyển tiền sai.** Trong sandbox, kiểm quyền/eligibility với dữ liệu test và tác vụ được cấp phép, sau đó dừng ở điểm đã đủ chứng cứ. Ngăn thanh toán production khi có nghi ngờ kiểm soát là ưu tiên nghiệp vụ.

### 7.2. D03: Sai nhãn màn hình không ảnh hưởng số tiền

**Ca D03 độc lập**: report UAT hiển thị nhãn `"Ngày hóa đơm"` thay vì `"Ngày hóa đơn"`, nhưng field vẫn lấy đúng invoice date, filter/kỳ và tính toán không đổi. Với phạm vi này, defect có thể được triage **S4 / P3**, có ảnh chụp, ngôn ngữ UI, user role, browser, build và expected text.

Tuy nhiên, nếu nhãn sai khiến người dùng phân biệt nhầm **posting date với invoice date** và ký duyệt sai kỳ, mức ảnh hưởng phải đánh giá lại. Không dùng nhãn S4 chỉ vì đây là lỗi giao diện; yếu tố quyết định là **hậu quả nghiệp vụ thực**.

### 7.3. So sánh trực tiếp

| Tiêu chí | D01 G/L sai | D02 invoice control sai | D03 nhãn sai |
|---|---|---|---|
| Lớp bị ảnh hưởng | FI/MM account determination | MM-IV/AP/payment control + authorization | UI/report |
| Tác động chính | Sai số dư từng GR/IR account, có thể lệch khóa sổ | Nguy cơ chi tiền không phù hợp trước kiểm soát | Trình bày, có thể có workaround |
| Bằng chứng quyết định | FI lines và GR/IR theo account/item | Invoice status/block + payment eligibility/role | Screenshot + dữ liệu trường vẫn đúng |
| Severity dự kiến | S2 | S1/S2 theo mức rủi ro thực | S4 nếu thực sự không gây nhầm nghiệp vụ |
| Retest | GR1 → IR1 và kiểm G/L | Invoice 100 khi chỉ GR 60, kiểm block và role | Kiểm label trên locale/build mới |
| Regression | Plant/material/PO variants, reversal, price difference | Invoice đúng 60, invoice vượt hạn, authorized release | Các locale/report liên quan |

## 8. Triage và bằng chứng: từ ticket mơ hồ đến defect có thể xử lý

### 8.1. Mẫu ticket tối thiểu

Không đủ khi báo “invoice post bị sai”. Một defect hữu dụng cần:

| Nhóm | Trường bắt buộc / khuyến nghị | Lý do |
|---|---|---|
| Identity | Defect ID, title mô tả hiện tượng, test case/requirement, liên kết ticket trùng nếu có | Phân biệt lỗi và phạm vi |
| Context | System/tenant/client, build, release, role/user test, company code, plant, period/currency | Có thể tái hiện đúng môi trường |
| Prerequisites | Dữ liệu chủ, cấu hình, PO, GR, invoice, trạng thái trước khi test | Không đoán các bước bị thiếu |
| Reproduction steps | Số thứ tự, thao tác, đầu vào, quyền, điều kiện được duyệt | Người xử lý có thể làm lại |
| Expected | Assertion số lượng, amount, G/L, status hoặc workflow **theo baseline** | Định nghĩa thế nào là đạt |
| Actual | Bằng chứng sai lệch cụ thể, timestamp, số FI/material/logistics docs | Ngăn kết luận dựa trên cảm giác |
| Business impact | Tiền, stock, AR/AP, tax, period close, security, số unit/giao dịch | Chọn severity/risk |
| Triage decision | Valid/duplicate/CR/blocked, S/P, owner, ETA target nếu đã duyệt | Phân công minh bạch |
| Fix trail | Root cause, config/code/master-data change, transport/build, deployment result | Xác minh đã sửa đúng nguồn |
| Verification | Retest run, actual/expected, regression cases, evidence, QA/business approval | Có điều kiện đóng ticket |

**Bảo vệ dữ liệu:** không đính mật khẩu, token, thông tin ngân hàng hoặc dữ liệu cá nhân đầy đủ không cần thiết vào ticket. Có thể dùng test vendor/PO và che các giá trị nhạy cảm, đồng thời giữ được ID tham chiếu trong kho lưu bằng chứng được phân quyền.

### 8.2. Bộ chứng cứ chứng minh sai lệch liên phân hệ

Với D01, ít nhất cần:

1. **PO history:** PO/item, material, vendor, quantity và giá.
2. **Material document GR1:** movement `101`, `60 EA`, posting date, batch/location nếu áp dụng.
3. **FI document của GR1:** G/L inventory Nợ 6m, `191100` Có 6m.
4. **Logistics invoice và FI document của IR1:** gross 6,6m, VAT 0,6m, Nợ `191199` 6m.
5. **G/L line items theo PO/item/company code/period:** dư Có trên `191100`, dư Nợ trên `191199`; không cộng gộp để che sự lệch.
6. **Baseline account determination đã duyệt** và dữ liệu cấu hình effective ở QAS build đó.
7. **Test run metadata:** thực hiện bởi ai, lúc nào, expected/actual, record ID, evidence link.

Một screenshot “Post successful” không thay được các chứng từ. Ngược lại, nếu log cho thấy invoice chưa post mà test yêu cầu FI/AP, test có thể đang **blocked hoặc failed ở bước khác**, cần định danh đúng nguyên nhân trước khi kết luận G/L mapping sai.

## 9. Sửa lỗi, retest và regression có kiểm soát

### 9.1. Điều kiện để ticket vào Ready for Retest

Owner fix xác nhận ít nhất:

- **Root cause có bằng chứng**, không chỉ có giả thuyết.
- Change/config/code/data correction được phê duyệt với **change ID**, đối tượng bị tác động và phạm vi.
- Fix đã **deploy trong đúng tenant/client và build kiểm thử**; transport import log/feature flags/jobs/interfaces được kiểm.
- Dữ liệu test và hướng reset/recreate chứng từ đã chuẩn bị. Chứng từ FI đã post thường không thể bị “sửa tại chỗ” tùy tiện; cần tạo testcase mới hoặc quy trình reversal hợp lệ.
- Có test notes và các case hồi quy đề xuất; người retest không phải đoán phải kiểm gì.

Ví dụ với D01: `BUILD-UAT-02` đã chứa fix mapping cho invoice của `RM-BOLT-20` tại company code `1000`. Nếu FI document sai cũ vẫn còn trong QAS, **không dùng số dư cộng dồn giữa hai test run** để kết luận fix vẫn lỗi; chọn PO mới không lẫn chứng từ cũ hoặc cô lập bằng document IDs.

### 9.2. Retest D01 trên bộ dữ liệu mới

| Bước | Thực hiện sau fix | Expected evidence |
|---|---|---|
| `RT-01` | Xác nhận tenant/build/config và tài khoản `191100` | Change/transport log, config effective |
| `RT-02` | Tạo PO 100 EA cùng loại, chưa có dữ liệu kho từ run cũ | PO key mới, baseline đúng |
| `RT-03` | GR 60 EA | Material doc và FI `Inventory Dr 6m / 191100 Cr 6m` |
| `RT-04` | IR 60 EA, cùng PO/GR, thuế theo case | FI `191100 Dr 6m + Input VAT Dr 0,6m / AP Cr 6,6m` |
| `RT-05` | Đối chiếu theo PO item, G/L và run | `191100` net 0; `191199` **0 phát sinh từ fixture mới**; AP open 6,6m |
| `RT-06` | Lưu kết quả mới và chữ ký người kiểm | Test run *Passed* nếu đủ assertions, hoặc *Failed/Reopened* kèm actual |

Retest phải so **actual vs expected trên chứng từ mới**. Không cần chạy payment mới để kết luận D01 đã sửa nếu phạm vi D01 dừng tại IR; nhưng có thể thêm payment vào regression để kiểm chuỗi P2P.

### 9.3. Regression test sau fix

Một fix account determination có thể ảnh hưởng nhiều loại nghiệp vụ. Chọn regression dựa trên **phạm vi cấu hình thực sự tác động**, tối thiểu cân nhắc:

| Case hồi quy | Vì sao cần |
|---|---|
| GR1/IR1 cùng material và plant | Chứng minh lỗi gốc không tái xuất |
| GR2/IR2 40 EA | Kiểm nhiều receipt/invoice, số dư tổng sau toàn luồng |
| Khác material với valuation class/account khác | Phát hiện fix quá rộng làm hỏng mapping nhóm vật tư khác |
| Khác plant/company code trong phạm vi account determination thay đổi | Phát hiện gán sai account tại phạm vi tổ chức khác |
| Reversal của GR/invoice, return/credit memo nếu nghiệp vụ hỗ trợ | Đảm bảo tài khoản đảo đúng và không tạo orphan GR/IR |
| Price variance hoặc planned delivery cost theo test scope | Tránh áp sai tài khoản cho chênh lệch hợp lệ |
| Invoice với tax code và approval bình thường | Đảm bảo VAT/AP và payment block không bị thay đổi ngoài dự kiến |
| Payment/clearing invoice đúng | Kiểm luồng downstream FI-AP, bank/bank clearing nếu bị ảnh hưởng |

**Không buộc mọi fix chạy toàn bộ test suite ngay lập tức**, nhưng cần ma trận tác động và lập luận regression scope đủ cho rủi ro. Nếu defect S1/S2 ảnh hưởng account determination dùng chung nhiều company codes, không thể chỉ retest một invoice rồi tuyên bố an toàn cho cả tập đoàn.

### 9.4. Khi retest vẫn thất bại

Ví dụ trên `BUILD-UAT-02`, IR1 vẫn Nợ `191199`: đánh dấu **Retest Failed → Reopened**, bổ sung số chứng từ run mới, log transport/config hiện hành và ảnh chụp khác biệt. Phân biệt hai khả năng:

- Fix **chưa thực sự deploy/active** hoặc test vào nhầm client.
- Fix đã deploy nhưng **root cause sai hoặc còn nhánh chưa xử lý**.

Nếu sau fix D01 đã đạt nhưng phát sinh một lỗi mới ở invoice reversal, liên kết defect mới với change gốc, đánh giá severity và theo dõi regression. Không xóa lịch sử D01; quy định dự án có thể **reopen** cùng ticket nếu là cùng root cause/symptom hoặc mở **linked defect** nếu là side effect độc lập.

## 10. Điều kiện nghiệm thu lại và quyết định release/UAT

### 10.1. Ba tầng điều kiện PASS

**Tầng 1 — Technical fix readiness:** change có ID, được review, deploy thành công đúng client, transport log sạch theo phạm vi, cấu hình/feature flags và test data sẵn sàng. Đây chỉ là quyền bắt đầu retest.

**Tầng 2 — Functional retest acceptance:** test case ban đầu trên **build sau fix** chạy đúng tiền điều kiện; toàn bộ assertion có bằng chứng gồm quantities, statuses, FI/AP/stock/tax/accounts, role và kỳ. Bất kỳ bước bắt buộc nào chưa chạy → không đánh dấu Passed. Với D01, điều kiện cốt lõi là **GR/IR `191100` offset đúng**, **không có debit sai `191199` từ run mới**, số AP và stock đúng.

**Tầng 3 — End-to-end/UAT sign-off:** regression đã đạt theo scope rủi ro, các bước liên phân hệ còn đúng, không có blocker release chưa xử lý, dữ liệu thử và phân quyền được xác minh, business owner/Finance sign-off và các rủi ro tồn đọng có quyết định rõ.

### 10.2. Bộ exit criteria mẫu

| Điều kiện | Mục tiêu chốt trong bài | Bằng chứng / người duyệt |
|---|---|---|
| Coverage yêu cầu quan trọng | **100% mandatory control tests** trong scope đã thực hiện hoặc có decision chính thức | RTM requirement ↔ test case ↔ test run; QA lead |
| Defect S1 | **Không còn S1 mở** trong phạm vi go-live | Defect list, triage, process owner/release board |
| Defect S2 | **Không còn S2 mở** ở luồng critical; ngoại lệ chỉ theo quy trình risk acceptance đã duyệt nếu dự án cho phép | Finance/process owner + release owner |
| S3/S4 tồn đọng | Có owner, kế hoạch xử lý, workaround đủ dùng và phê duyệt nếu được mang sang release | Defect waiver/deferral record |
| Retest lỗi đã fix | Có test run mới với actual = expected, đúng build và document references | QA + SAP functional |
| Regression | Các case liên quan đến change đã đạt; side effect được xử lý | QA + owners phân hệ |
| Data reconciliation | Stock/MM, AP/FI, GR/IR, taxes, CO và trạng thái chứng từ khớp khi thuộc scope | Process owner/Finance |
| Security/SoD | Quyền test đúng role; không có đường bỏ qua kiểm soát trọng yếu | Security owner/control owner |
| Deployment traceability | Có change/transport ID, client/build, rollback hoặc containment plan | Release manager |
| Sign-off | Người có thẩm quyền xác nhận phạm vi, kết quả, residual risks và bản release cụ thể | Biên bản UAT/release approval |

**Các tỷ lệ 100% ở đây áp dụng cho tập test kiểm soát bắt buộc của bài**, không yêu cầu “mọi test trong mọi hệ thống SAP phải pass 100%”. Mỗi dự án phải định nghĩa rõ scope, release gate, tiêu chí được phép waive và người chấp nhận rủi ro trước ngày nghiệm thu. Không ghi “0 critical bugs” nếu danh sách S1 đang bị đổi nhãn hoặc ticket vẫn ở Deferred mà chưa được duyệt.

### 10.3. Quy trình xin hoãn defect có kiểm soát

Một defect có thể được **Deferred** chỉ khi quyết định đáp ứng chính sách release, không phải vì thiếu thời gian. Hồ sơ tối thiểu:

1. Defect ID, requirement/test case, mức S/P **trước và sau triage** với lý do.
2. Phạm vi ảnh hưởng (company code/plant/doc type/user role), giá trị và tình huống có thể gây lỗi.
3. **Workaround đã thử thành công** và cách phát hiện giao dịch có nguy cơ; nếu không có workaround thì ghi rõ.
4. Mức độ residual risk, owner vận hành, thời hạn khắc phục/retest, mốc release, cơ chế escalation.
5. Phê duyệt đúng người cho **risk acceptance**, kèm nội dung không bị ảnh hưởng, bằng chứng kiểm soát bổ sung nếu có.

Ví dụ không thể hoãn S2 **GR/IR sai trong luồng mua hàng cốt lõi** bằng cách ghi “Finance sẽ xử lý tay mỗi tháng” khi chưa chứng minh volume, rủi ro nhầm account, quyền hạch toán điều chỉnh và khả năng detect mọi trường hợp. Một manual workaround có thể tạo thêm rủi ro audit; phải được đánh giá chứ không tự coi là giải pháp.

### 10.4. Các quyết định cần phân biệt

```text
FIX IMPLEMENTED       ≠ READY FOR RETEST nếu chưa deploy đúng tenant
READY FOR RETEST      ≠ RETEST PASSED
RETEST PASSED         ≠ REGRESSION PASSED
REGRESSION PASSED     ≠ UAT / RELEASE APPROVED
DEFECT DEFERRED       ≠ DEFECT CLOSED
INVOICE POSTED        ≠ INVOICE APPROVED FOR PAYMENT
FI DOCUMENT BALANCED  ≠ ACCOUNT / PO-ITEM RECONCILED
```

## 11. Quản lý defect board và chỉ số kiểm thử

### 11.1. Bảng theo dõi ở mức release

| Defect ID | Test case | Severity | Priority | Trạng thái | Owner | Release impact | Bước tiếp theo |
|---|---|---|---|---|---|---|---|
| `DEF-P2P-001` | `TC-P2P-02` | S2 | P1 | Ready for Retest | FI/MM | Block nghiệm thu luồng GR/IR cho đến khi retest + regression | Tạo run mới kiểm `191100` |
| `DEF-P2P-002` | `TC-P2P-NEG-01` | S1 (chờ triage xác nhận) | P0 | Assigned | MM-IV/AP/Security | Nguy cơ thanh toán invoice không phù hợp | Kiểm block và payment authorization |
| `DEF-UI-003` | `TC-UI-03` | S4 | P3 | Open | UI owner | Có thể xin defer nếu không gây hiểu nhầm | Sửa nhãn, test locale |

Đây là **snapshot giả lập để diễn tập quyết định**. Không tự lấy dòng `Ready for Retest` hoặc `Assigned` làm bằng chứng lỗi đã xong. Nếu D02 triage xác nhận S1, điều kiện exit mẫu **không cho phép go-live khi S1 còn mở**, trừ khi dự án có quy trình emergency governance riêng có thẩm quyền và không vi phạm các hard controls.

### 11.2. Các metric hữu ích và cách tránh làm đẹp số

| Chỉ số | Công thức/định nghĩa gợi ý | Không nên kết luận |
|---|---|---|
| Test execution rate | Test runs đã có verdict / tổng test runs theo kế hoạch trong scope | Execution cao = chất lượng tốt |
| Pass rate | Test runs Passed / số test đã thực thi có verdict hợp lệ | Tỷ lệ cao = không còn S1 |
| Open defects by severity | Đếm S1/S2/S3/S4 đang mở **sau khi xử lý duplicate** | Tổng defect thấp = không có rủi ro lớn |
| Defect aging | Số ngày từ lúc log đến mốc xét, tách theo trạng thái | Ticket lâu luôn là lỗi kỹ thuật khó |
| Reopen rate | Defect bị reopen / defect đã vào vòng retest/verified trong phạm vi đo | Reopen thấp luôn = sửa tốt, nếu test kém |
| Regression coverage | Các case tác động đã chạy / danh sách case đã duyệt | 100% là đủ nếu impact scope bị đánh giá quá hẹp |
| Defect leakage | Lỗi hợp lệ phát hiện sau release thuộc phạm vi test trước đó | Mọi incident production là lỗi QA |

Mọi dashboard cần **snapshot date, build/release, scope, counting rules và open/closed definitions**. Không tính ticket Duplicate như defect mới độc lập, không tính Blocked thành Passed, không “đóng hàng loạt” defect thiếu evidence để cải thiện burn-down.

## 12. Bài tập tình huống độc lập

Người học có thể dùng bảng chứng từ mô phỏng nếu không có sandbox SAP. **Mỗi ca D01, D02, D03 độc lập**; không dùng cùng một invoice chạy lại nhiều lần mà không reset dữ liệu hợp lệ. Đề bài tách khỏi đáp án ở mục sau.

### Bài 1 — Mở và định nghĩa defect D01

1. Từ dữ liệu D01, viết defect title, preconditions, 5–7 bước tái hiện và **ba assertion FI/stock** có giá trị số cụ thể.
2. Tính số dư GR/IR trên `191100` và `191199` sau GR1 và IR1 **theo actual**, so với **expected**; giải thích vì sao tổng hai tài khoản bằng 0 không đủ chứng minh kết quả đúng.
3. Đề xuất severity, priority và ba bằng chứng cần cho Finance sign-off.
4. Nếu một analyst phản biện `191199` là tài khoản clearing hợp lệ trong hệ thống khác, cần kiểm tài liệu hoặc cấu hình nào để quyết định ticket hợp lệ?

### Bài 2 — Retest và regression sau fix

Giả sử functional owner đã sửa mapping, change `CHG-2026-1112`, transport `TR-TEST-112`, build UAT mới `BUILD-UAT-02`.

1. Những điều kiện nào phải được xác nhận trước khi chuyển defect từ `In Progress` sang `Ready for Retest`?
2. Tạo checklist retest ngắn gồm GR1 60 EA, IR1 60 EA và đối chiếu G/L/AP. Mỗi bước phải có expected và evidence.
3. Chọn **ít nhất bốn regression cases** có liên quan đến account determination và nêu vì sao cần.
4. Nếu sau fix `191100=0` nhưng `191199` vẫn phát sinh Nợ 6m từ **invoice của test run mới**, được đóng ticket không? Phải ghi trạng thái và hướng điều tra gì?

### Bài 3 — Severity, priority và negative testing

1. Ca D02 (invoice 100 EA dù mới GR 60 EA và không bị payment block): tính quantity, net/gross variance; đánh giá nguy cơ theo kiểm soát đã duyệt.
2. Nếu hóa đơn được post **nhưng blocked for payment và user không đủ quyền release**, liệu có nhất thiết là defect theo baseline bài không? Nêu bằng chứng.
3. Ca D03 sai nhãn có thể S4 trong trường hợp nào? Khi nào phải đánh giá lên mức cao hơn?
4. Nêu một ví dụ defect **severity cao nhưng priority không phải ngay lập tức**, yêu cầu phê duyệt gì để tránh che rủi ro?

### Bài 4 — Quyết định UAT sign-off

Giả sử đến buổi UAT review:

- D01 ở trạng thái **Retest Passed**, nhưng regression liên quan reversal **chưa chạy**.
- D02 được xác nhận là **S1 Open**.
- D03 **S4 Open**, có workaround về cách đọc nhãn và owner/target fix.
- Tỷ lệ test Passed chung là **98%**.

Hãy quyết định UAT release gate theo tiêu chí mẫu mục 10; phân biệt điều kiện có thể hoãn, điều kiện không thể hoãn, ai ký phê duyệt và những bằng chứng còn thiếu. Không dùng mỗi tỷ lệ pass 98% làm quyết định.

### Bài 5 — Lập dashboard defect không sai mẫu số

Một sprint có **12 ticket được log**, trong đó **2 Duplicate** liên kết ticket gốc, **1 Change Request**, **1 test Blocked do môi trường**, **8 defect hợp lệ**. Trong 8 defect hợp lệ có **2 Closed**, **3 Open**, **2 Ready for Retest**, **1 Reopened**.

1. Bao nhiêu **defect hợp lệ**? Bao nhiêu **chưa đóng**? Không nên đưa ticket nào vào mẫu số tỷ lệ đóng defect?
2. Tính tỷ lệ đóng defect hợp lệ và giải thích vì sao chỉ số này không phản ánh độ nguy hiểm nếu vẫn có S1 Open.
3. Thiết kế ba cột dashboard bắt buộc để tránh người xem tưởng `Ready for Retest` là `Closed`.

## 13. Đáp án và tự đối chiếu

<details>
<summary>Mở đáp án sau khi tự hoàn thành bài tập</summary>

### Bài 1

- Defect D01 chỉ hợp lệ sau khi xác nhận baseline `REQ-P2P-GL-01` quy định G/L GR/IR là **`191100`** cho chính PO/item/plant và invoice scenario.
- Actual sau GR1+IR1: `191100` dư **Có 6.000.000**, `191199` dư **Nợ 6.000.000**; expected cả hai **0**. AP open **6.600.000**, stock **60 EA** theo case. Vì net hai G/L bằng 0 nhưng **từng account sai**, phải đối chiếu theo PO item/G/L.
- Severity **S2**, priority **P1** là xuất phát điểm hợp lý trong bài; triage phải xác nhận phạm vi và ảnh hưởng đóng sổ để có thể điều chỉnh. Bằng chứng gồm FI GR/IR line items, PO/material documents, configuration/account baseline và logistics invoice.

### Bài 2

- Ready for Retest đòi fix đã phê duyệt, **deploy đúng `QAS-100` và `BUILD-UAT-02`**, có transport/change evidence, test data mới và hướng kiểm.
- Retest: sau GR1 **`191100` Có 6m**; sau IR1 **`191100` Nợ 6m**, input VAT **Nợ 0,6m**, AP **Có 6,6m**; net `191100=0`, `191199` không có phát sinh từ test run mới. Kiểm FI/material/invoice document IDs của lần chạy này.
- Regression nên có GR2/IR2, material valuation class khác, company code/plant chịu tác động, reversal/return, price difference, VAT/payment control khi liên quan. Nếu `191199` vẫn nhận debit 6m từ run mới, retest **Failed/Reopened**; không đóng ticket chỉ vì `191100` tình cờ bằng 0 do dữ liệu khác.

### Bài 3

- D02: **40 EA** vượt phần GR; net gap **4.000.000 VND**, gross gap **4.400.000 VND** theo VAT giả định. Nếu user có thể thanh toán trước xử lý, đây là lỗi kiểm soát nghiêm trọng cần triage S1/S2, phạm vi quyền và tài chính.
- Invoice **posted but blocked for payment** có thể **đúng expected** trong baseline case; phải kiểm không thể chọn thanh toán, trạng thái block và quy trình release đúng quyền.
- D03 có thể S4 nếu chỉ sai nhãn và không làm người dùng hiểu sai kỳ/chứng từ; phải nâng nếu ảnh hưởng hành động, kiểm soát hoặc báo cáo.
- Severity cao nhưng priority P2 chỉ có thể hợp lý ở phạm vi không nằm trong release hiện tại và được **risk owner/board** phê duyệt kiểm soát/hoãn; các hard release blockers vẫn giữ.

### Bài 4

- **Không đủ điều kiện sign-off/go-live theo exit criteria của bài**, vì **D02 S1 Open**; D01 chưa đạt regression reversal dù retest passed.
- D03 S4 có thể defer nếu có owner, kế hoạch, bằng chứng workaround và phê duyệt rủi ro. Tỷ lệ **98% Passed không bù được một S1**.
- Cần sửa/retest D02 và kiểm security/payment control, hoàn tất regression D01, xác minh FI/MM/AP reconciliations, rồi để **business process owner, FI controller, QA/release owner** ký đúng scope/build và residual risk.

### Bài 5

- Có **8 defect hợp lệ**. Trong số đó **2 Closed, 6 chưa đóng** (3 Open + 2 Ready for Retest + 1 Reopened).
- Tỷ lệ đóng defect hợp lệ: **2/8 = 25%**. Không lấy **12** làm mẫu số, vì có 2 Duplicate, 1 CR và 1 test Blocked không được xác nhận là defect. Không xem trạng thái Ready for Retest là Closed.
- Dashboard nên thể hiện ít nhất **severity**, **lifecycle status**, **test/run/build + evidence**; bổ sung owner, age, target release và blocker flag để ra quyết định.

</details>

## 14. Checklist đóng defect và nghiệm thu lại

- [ ] Test case/requirement được duyệt, có expected cụ thể và test run có **tenant, build, user, posting period, test data**.
- [ ] Defect có reproduce steps và **actual vs expected**, số chứng từ/amount/account/status tương ứng; evidence được lưu an toàn.
- [ ] Đã triage phân biệt defect hợp lệ với test data/setup, duplicate, CR hoặc môi trường blocked.
- [ ] Severity dựa trên **hậu quả nghiệp vụ**; priority dựa trên thời hạn/risk; owner và phạm vi ảnh hưởng được chỉ định.
- [ ] Root cause được kiểm bằng cấu hình, master data, FI/CO, SD/MM, interface, authorization, change history, không chỉ sửa hiện tượng.
- [ ] Fix có change/transport ID, deploy đúng build/client, log import và plan rollback/containment khi cần.
- [ ] Retest dùng dữ liệu hợp lệ/cô lập, có chứng từ mới, kiểm đúng lỗi gốc và đối chiếu FI/MM/AP/tax/stock theo scope.
- [ ] Regression coverage phản ánh phạm vi account determination/logic chung và tác động downstream, không chỉ một happy path.
- [ ] Test run **Blocked** không bị coi Passed; retest fail dẫn đến reopen/linked defect có chứng cứ.
- [ ] Deferred defect có documented workaround, residual risk, owner, deadline, người duyệt và không vi phạm hard gate.
- [ ] Release/UAT không chỉ dựa vào pass rate; **không có S1 chưa xử lý trong phạm vi gate** theo tiêu chí mẫu và S2 critical đã được giải quyết đúng quy trình.
- [ ] Biên bản nghiệm thu xác định rõ **scope, release/build, test coverage, defect status, approvals, rủi ro tồn đọng** và trách nhiệm sau go-live.

**Nguyên tắc chốt:** defect chỉ được xem là hoàn tất khi có **kết quả chạy lại đúng trên bản sửa**, có chứng cứ rằng **những luồng liên quan không bị hỏng**, và người chịu trách nhiệm nghiệp vụ **chấp nhận rủi ro còn lại**. Một ticket chuyển sang “Fixed” hay một bút toán FI tự cân đối không tự thay thế được retest, reconciliation và quyết định nghiệm thu.
