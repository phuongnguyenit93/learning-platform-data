# Bảo vệ hồ sơ tư vấn với bảng giá trị trước và sau cấu hình, ca từ chối và xác nhận của chủ quy trình

## 1. Kết quả học tập và ý nghĩa của việc “bảo vệ hồ sơ”

Một chuyên viên SAP Functional không hoàn tất nhiệm vụ chỉ vì đã sửa một giá trị customizing hoặc nhập transport thành công. **Hồ sơ tư vấn** cần chứng minh thay đổi giải quyết đúng yêu cầu nghiệp vụ, chỉ tác động đúng phạm vi, có các trường hợp **phải được chấp nhận** và **phải bị từ chối**, đồng thời có **chủ quy trình xác nhận** kết quả dựa trên chứng từ, dữ liệu và bằng chứng tái kiểm.

Bài thuộc chương **Thực hành cấu hình** của mô-đun **SAP_FUNCTIONAL**: thực hành cấu hình và kiểm chứng quy trình tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics; đối chiếu dữ liệu chủ, chứng từ và bút toán xuyên phân hệ để phát hiện sai lệch. Người học đóng vai chuyên viên tư vấn, chuẩn bị một bộ hồ sơ có thể trình bày trước **Process Owner, Finance Controller, Key User, SAP Functional Lead và đơn vị quản lý thay đổi**.

Sau bài học, người học có thể:

1. Biên soạn **change dossier** có yêu cầu, phạm vi, thiết kế, điều kiện tiên quyết, rủi ro và chuỗi bằng chứng.
2. Lập bảng **trước cấu hình – sau cấu hình – kết quả kiểm thử thực tế** theo khóa xác định đầy đủ, không chỉ chụp hai màn hình.
3. Thiết kế **positive test**, **negative/rejection test** và **regression test** để chứng minh thay đổi hoạt động đúng và không lan ra ngoài phạm vi.
4. Kiểm số lượng/chứng từ phát sinh và trạng thái nghiệp vụ để phát hiện **posting trùng, sai company code hoặc sai kỳ**.
5. Phân biệt **người kiểm thử xác nhận kết quả**, **chủ quy trình chấp thuận về nghiệp vụ** và **người quản lý thay đổi cho phép triển khai**.
6. Trả lời các câu hỏi phản biện bằng số liệu, document ID, message, log và quyết định đã phê duyệt.

**Phạm vi và giới hạn:** tình huống chính dùng kiểm soát **FI posting period** trong hệ thống SAP giả định để minh họa cấu trúc hồ sơ. Tên company code, variant, G/L, ngày, message và lượng tiền đều là **dữ liệu đào tạo**, không phải hướng dẫn mở kỳ trên hệ thống thật. Chức năng, giao diện và thẩm quyền cấu hình phụ thuộc SAP ECC/S/4HANA, edition, localization, role và chính sách doanh nghiệp. **Không thực hành thay cấu hình hoặc post dữ liệu thử trực tiếp trên production.**

## 2. Bộ hồ sơ tư vấn phải chứng minh điều gì?

### 2.1. Năm câu hỏi khi bảo vệ kết quả

| Câu hỏi của người thẩm định | Cần đưa ra | Câu trả lời chưa đạt |
|---|---|---|
| **Tại sao phải đổi?** | Business requirement, hiện trạng có bằng chứng, tác động nếu giữ nguyên | “Người dùng yêu cầu sửa” mà không có quy tắc nghiệp vụ |
| **Đổi đúng chỗ chưa?** | Đối tượng cấu hình, khóa tổ chức, giá trị cũ/mới, phạm vi liên quan | Một ảnh chụp không thấy system/client/company |
| **Kết quả tốt lên ở đâu?** | Positive test có expected/actual, chứng từ thật và bút toán đúng | “Màn hình hiện thông báo thành công” |
| **Điều gì vẫn phải bị chặn?** | Negative tests, full error message, kiểm không có posting ngoài phạm vi | Chỉ thử đường thành công, không kiểm kỳ khác/công ty khác |
| **Ai chịu trách nhiệm chấp nhận?** | Biên bản UAT và ký xác nhận của Process Owner, các ngoại lệ, go/no-go | Người cấu hình tự ký duyệt thay Finance/Business |

Hồ sơ có giá trị khi người khác **có thể tái lập**: đọc yêu cầu, xác định bộ dữ liệu, chạy lại test trong môi trường tương đương, so expected/actual và đi đến cùng kết luận. Ảnh chụp là **bằng chứng hỗ trợ**, không thay thế số chứng từ, log hoặc quyết định phê duyệt.

### 2.2. Chuỗi truy vết tối thiểu

~~~mermaid
flowchart LR
    A["Yêu cầu nghiệp vụ BR"] --> B["Thiết kế và phạm vi cấu hình"]
    B --> C["Bảng giá trị Before / After"]
    C --> D["Positive, Negative và Regression Tests"]
    D --> E["Chứng từ, thông báo và log"]
    E --> F["Đối chiếu FI/MM/SD/CO có liên quan"]
    F --> G["UAT sign-off của Process Owner"]
    G --> H["Quyết định go/no-go và bàn giao"]
~~~

Mọi mắt xích phải dùng **ID liên kết**. Ví dụ yêu cầu BR-FI-01 nối tới thay đổi CR-FI-01, dòng cấu hình CFG-01, test POS-01/NEG-01/REG-01 và bằng chứng EV-01…EV-06. Nếu thiếu liên kết, người kiểm toán khó chứng minh đúng phiên bản thiết kế đã được kiểm thử và phê duyệt.

### 2.3. Những thành phần trong bộ bàn giao

| Thành phần | Nội dung bắt buộc | Trạng thái mong đợi |
|---|---|---|
| **Business requirement** | Lý do, process owner, phạm vi tổ chức, mức ưu tiên, nguyên tắc không được vi phạm | APPROVED trước khi chỉnh |
| **Solution design** | Rule cũ, rule mới, phụ thuộc, phạm vi kỹ thuật, hiệu lực | Được Functional/Process Owner duyệt |
| **Before/after matrix** | Khóa cấu hình, old/new, system/client, thời điểm và ảnh/chứng cứ | Mọi dòng có bằng chứng |
| **Test data and results** | Expected/actual, positive, negative, regression, reviewer | Không còn blocker nghiêm trọng |
| **Impact assessment** | Master, open documents, FI/CO, SD/MM/PP, interface/reporting | Có owner từng rủi ro |
| **Defect/exception log** | Lỗi, mức độ, nguyên nhân, xử lý, retest | Đóng hoặc chấp nhận bằng văn bản |
| **Transport/cutover** | Object, import order, rollback/forward fix, smoke test | Sẵn sàng theo quy trình change |
| **Sign-off** | Người duyệt, phạm vi được chấp nhận, điều kiện, ngày/phiên bản | Có ý kiến rõ, không chỉ chữ ký |

Không được dùng một hồ sơ chỉ có ảnh trước/sau để thay thế cho hồ sơ nghiệm thu: hình ảnh không cho biết hành vi nghiệp vụ **trong trường hợp từ chối** hoặc việc hệ thống vẫn hạch toán đúng các giao dịch khác.

## 3. Ca thực hành xuyên suốt: kiểm soát kỳ ghi sổ FI

### 3.1. Yêu cầu nghiệp vụ giả định

Doanh nghiệp cần cho phép company code **C100** nhập các bút toán điều chỉnh chi phí thông thường vào **tháng 12/2026** trong môi trường QAS, nhưng vẫn phải chặn posting sang **tháng 01/2027** hoặc vào kỳ nằm ngoài phạm vi được phép. Company code **C200** không nằm trong yêu cầu và phải **giữ nguyên** cấu hình cũ.

| Thuộc tính | Dữ liệu bài lab |
|---|---|
| Change request | **CR-FI-2026-011** |
| Business requirement | **BR-FI-011:** cho C100 ghi sổ vào 12/2026, không mở 01/2027 |
| Environment | **QAS**, client **210** (giả định) |
| Company code mục tiêu | **C100**, local currency **VND** |
| Company code đối chứng | **C200**, local currency **VND** |
| Posting period variant của C100 | **ZP10** |
| Posting period variant của C200 | **ZP20** |
| Fiscal year variant | Giả định cả hai theo **năm dương lịch**, không xét kỳ đặc biệt |
| Loại nghiệp vụ được thử | **FI general journal entry**, document type giả định **SA**, chỉ gồm hai dòng G/L |
| G/L chi phí | **642100**, Nợ 3.000.000 VND |
| G/L chi phí phải trả | **335100**, Có 3.000.000 VND |
| Phạm vi thay đổi | Kiểm soát khoảng kỳ FI cho variant ZP10, **không** sửa tài khoản, không thay variant assignment |
| Quy tắc nghiệm thu | C100 12/2026 được post; C100 01/2027, C100 10/2026 và C200 12/2026 phải bị từ chối theo baseline |

Trong ví dụ, bản ghi posting period cho **account type “+”** được giả định áp dụng cho các G/L dùng trong thử nghiệm, không có dòng kiểm soát bổ sung/ngoại lệ hoặc authorization check làm thay đổi kết quả dự kiến. **Đây là điều kiện tiên quyết cần được người học kiểm tra**, không phải khẳng định account type “+” luôn đủ cho mọi nghiệp vụ SAP. Nếu hệ thống có kiểm soát bổ sung theo loại tài khoản, account interval hoặc authorization group, phải đưa chúng vào ma trận.

**Không suy luận từ tên ZP10 rằng C100 là công ty duy nhất dùng variant đó.** Bài giả định mapping đã được xác nhận: C100 → ZP10 và C200 → ZP20; trước triển khai thực tế cần kiểm **toàn bộ company code gán ZP10** và những nghiệp vụ dùng chung variant để xác định phạm vi ảnh hưởng.

### 3.2. Kết quả cần chứng minh

Những câu nói sau chỉ trở thành **kết luận đạt** khi có bằng chứng:

- “Đã mở đúng tháng 12/2026”: có ảnh/config readback thể hiện old/new **đúng variant, loại tài khoản và fiscal year**.
- “Bút toán điều chỉnh ghi sổ thành công”: có accounting document ở **C100 / 12/2026**, đủ Nợ/Có và reference.
- “Không vô tình mở tháng 01/2027”: ca thử **C100, posting date 10/01/2027** bị chặn và **không có FI document** tương ứng.
- “Không ảnh hưởng C200”: ca **C200, posting date 15/12/2026** vẫn bị từ chối trong điều kiện giả định, và mapping/config C200 không thay đổi.
- “Chủ quy trình đồng ý”: có sign-off nêu **đúng test run, kết quả, ngoại lệ và phạm vi phê duyệt**.

## 4. Trước khi đổi: kiểm cấu hình hiện tại và phụ thuộc

### 4.1. Khóa cấu hình phải đủ chi tiết

Trong SAP GUI ở hệ thống triển khai phù hợp, **OB52** là một điểm xem/duy trì posting periods FI thường gặp; công cụ và cách cấu hình có thể khác trên SAP S/4HANA Cloud. Đừng chỉ chụp tên transaction. Cần xác minh:

1. **Posting period variant** đã gán cho company code C100 và các company code khác.
2. Dòng kiểm soát **account type và account interval** nào thực sự áp dụng với hai G/L thử nghiệm.
3. **Period interval 1** (from/to period, fiscal year) trước/sau.
4. **Period interval 2, special periods** và authorization group nếu có.
5. **Fiscal year variant** và cách tính năm/kỳ từ posting date.
6. Trạng thái **open/closed** của các hệ thống liên quan, nhất là kiểm soát kỳ MM khi thử goods movement; mở FI không tự mở kỳ MM.
7. Vai trò người dùng, quyền post, quyền duy trì cấu hình và quyền duyệt UAT.
8. Các bút toán đang chờ trong đúng kỳ; open item, batch job và interface có thể tự động post sau thay đổi.

### 4.2. Bảng baseline trước chỉnh sửa

| Config / Rule ID | Khóa hoặc trường | Trước thay đổi (BEFORE) | Nguồn xác nhận |
|---|---|---|---|
| **CFG-01** | Company C100 → FI posting period variant | **ZP10** | Cấu hình assignment, EV-01 |
| **CFG-02** | Variant ZP10, account type +, period interval 1 | **Từ 11/2026 đến 11/2026** | Bản ghi cấu hình, EV-02 |
| **CFG-03** | Variant ZP10, interval 2/special periods | **Không mở thêm kỳ theo giả định** | Bản ghi cấu hình, EV-02 |
| **CFG-04** | Company C200 → FI posting period variant | **ZP20** | Assignment, EV-01 |
| **CFG-05** | Variant ZP20, account type +, interval 1 | **Từ 11/2026 đến 11/2026** | Config C200, EV-03 |
| **CFG-06** | Fiscal year variant C100/C200 | **Năm dương lịch** | Company code setting, EV-04 |
| **CFG-07** | G/L 642100 và 335100 ở C100 | **Active, cho phép ghi, đúng company code** | G/L master, EV-05 |
| **CFG-08** | Other account-type/range overrides | **Không gây khác biệt đối với test này** (phải xác minh) | Full config/rule review, EV-06 |

**Baseline phải được chụp trước khi chỉnh sửa.** Không được dùng ảnh “after” rồi ghi chú bằng tay đó là giá trị cũ. Tối thiểu mỗi ảnh/bản trích cần thể hiện **system, client, variant, key, giá trị, timestamp và người trích xuất**; thông tin nhạy cảm phải được che theo chính sách.

### 4.3. Baseline behavior: thử ca trước thay đổi

Để chứng minh cấu hình cũ không cho phép tháng 12 ở C100, tạo một **test case dự kiến post** hai dòng cân đối vào ngày 15/12/2026 tại QAS. Kỳ vọng **bị từ chối theo cấu hình baseline**, không phải bởi thiếu master hoặc sai Nợ/Có. Ghi full message class/number nếu hệ thống hiển thị; chụp log và xác minh **không có FI document** được tạo.

**Đảm bảo dữ liệu test không đồng thời lỗi vì nguyên nhân khác:** nếu G/L bị khóa, user không có quyền post hoặc chứng từ thiếu trường bắt buộc, một lỗi không liên quan sẽ làm bằng chứng baseline vô giá trị.

## 5. Bảng Before → After → Expected → Observed

Bảng “trước và sau cấu hình” là trọng tâm của hồ sơ, nhưng nó chỉ đáng tin nếu có cả **giá trị mong đợi** và **giá trị thực đọc lại**.

### 5.1. Bảng thay đổi kỹ thuật

| ID | Đối tượng và khóa | BEFORE | AFTER dự kiến | AFTER quan sát trong QAS | Kết luận |
|---|---|---|---|---|---|
| **CFG-01** | C100 → period variant | ZP10 | **ZP10 (giữ nguyên)** | ZP10 | PASS: không đổi assignment |
| **CFG-02** | ZP10, type +, interval 1 | 11–11 / 2026 | **11–12 / 2026** | 11–12 / 2026 | PASS: mở thêm kỳ 12 |
| **CFG-03** | ZP10, interval 2 và special periods | Không mở | **Không đổi** | Không mở | PASS |
| **CFG-04** | C200 → period variant | ZP20 | **ZP20 (giữ nguyên)** | ZP20 | PASS |
| **CFG-05** | ZP20, type +, interval 1 | 11–11 / 2026 | **11–11 / 2026** | 11–11 / 2026 | PASS: không ảnh hưởng C200 |
| **CFG-06** | Fiscal year variant | Năm dương lịch | **Không đổi** | Không đổi | PASS |
| **CFG-07** | G/L 642100/335100 | Active | **Không đổi** | Active | PASS |
| **CFG-08** | Other type/range rules | Không ảnh hưởng test | **Không đổi** | Đã soát | PASS nếu có log và phê duyệt |

**Giá trị quan sát trong bảng chỉ là kết quả giả định của bài lab**. Khi làm trên hệ thống thực, người học **không điền PASS trước khi chạy**, mà thay bằng ảnh, màn hình/bản trích chính xác và trạng thái thực. Nếu QAS trả kết quả khác, ghi **FAIL/BLOCKED** và phân tích — không sửa cột “expected” cho trùng kết quả.

### 5.2. Bảng hành vi nghiệp vụ

| Test ID | Bộ dữ liệu | BEFORE | AFTER mong đợi | AFTER thực tế giả định | Evidence |
|---|---|---|---|---|---|
| **POS-01** | C100, FI SA, posting date **15/12/2026**, 3 triệu VND | Bị từ chối: kỳ 12 chưa mở | **Được post** đúng kỳ 12/2026 | Đã post, FI document hợp lệ | EV-10 |
| **NEG-01** | C100, FI SA, posting date **10/01/2027**, 3 triệu VND | Bị từ chối | **Tiếp tục bị từ chối** | Không có FI document | EV-11 |
| **NEG-02** | C200, FI SA, posting date **15/12/2026**, 3 triệu VND | Bị từ chối | **Tiếp tục bị từ chối** | Không có FI document | EV-12 |
| **NEG-03** | C100, FI SA, posting date **15/10/2026**, 3 triệu VND | Bị từ chối | **Tiếp tục bị từ chối** | Không có FI document | EV-13 |
| **REG-01** | C100, FI SA, posting date **15/11/2026**, 3 triệu VND | Được post theo rule cũ | **Vẫn được post** | Đã post đúng kỳ 11 | EV-14 |

**Lưu ý về REG-01:** cần dùng **chứng từ test riêng** và nhận diện đầy đủ để không nhầm với POS-01. Nếu phát sinh chi phí từ test trên QAS, ghi số test documents và cách clean-up/reversal theo quy trình môi trường. Không ghi thử nhiều lần vô tội vạ chỉ để có ảnh chụp.

### 5.3. Ba lớp “đã thay đổi”

| Lớp bằng chứng | Chứng minh được | Không chứng minh được |
|---|---|---|
| **Customizing after image/readback** | Key có giá trị 11–12/2026 trong client đang xem | FI posting đã thành công, account assignment đã đúng |
| **Transport/import log** | Object đã đi qua quy trình transport với trạng thái kỹ thuật | Quy tắc nghiệp vụ không gây lỗi hoặc có hiệu lực đúng cho C100 |
| **FI document + rejected tests** | Hành vi thật của ứng dụng theo test data | Toàn bộ quy trình P2P/O2C/PP đã được regression nếu chưa chạy |

Một hồ sơ bảo vệ tốt phải có cả **technical evidence, business evidence và governance evidence**.

## 6. Thực hành từng bước trong môi trường QAS

### Bước 1 — Chuẩn bị và xin quyền thí nghiệm

Chỉ thực hiện trong **QAS/client được cho phép**. Ghi change ID, scope, system/release, role user, process owner và test window. Kiểm tài khoản 642100 và 335100 hợp lệ, document type phù hợp, fiscal year variant, posting period variant assignment và không có các ràng buộc khác che khuất kết quả.

### Bước 2 — Lập ảnh hưởng và rủi ro

Trước khi sửa, tìm các công ty dùng chung ZP10, các posting tự động, jobs/interface liên quan C100, kỳ FI/MM, lịch close và các giao dịch đang chờ. Việc mở kỳ có thể cho phép **nhiều giao dịch khác**, không chỉ một FI general journal. Nhờ Finance xác nhận thời điểm và phạm vi nghiệp vụ có thể phát sinh.

### Bước 3 — Chụp baseline có khả năng tái kiểm

Lưu **EV-01…EV-06** như bảng mục 4, cộng thông tin thời điểm, biến thể variant và user chỉ đọc. Ghi lại tất cả dòng period control áp dụng, không cắt ảnh mất loại tài khoản/account range. Chạy test trước thay đổi và lưu message nếu có thể thực hiện an toàn.

### Bước 4 — Đề xuất thay đổi được duyệt

Trong tài liệu thiết kế, thể hiện duy nhất chênh lệch:

~~~text
Change ID: CR-FI-2026-011
System: QAS / Client 210 (giả định)
Object: FI Posting Period Variant ZP10
Applicable account type: + (đã xác minh cho các G/L test)
Period interval 1:
  BEFORE: 11/2026 → 11/2026
  AFTER : 11/2026 → 12/2026
Other rows/intervals/company assignments: UNCHANGED
Approved owner: Finance Process Owner C100
~~~

Nếu thao tác thực tế không đúng kiểu thay đổi dự kiến, dừng và xin duyệt **thiết kế lại**. Không “mở thêm” những kỳ khác chỉ để tạo thuận tiện cho test.

### Bước 5 — Thực hiện thay đổi ở đúng nơi theo quy trình

Functional/Config Owner thực hiện cập nhật được phê duyệt trên hệ thống và loại môi trường phù hợp với chiến lược change/transport của doanh nghiệp. Với một số loại customizing nhạy cảm như mở kỳ, cách duy trì và transport có thể được quản trị riêng; **không tự giả định mọi thay đổi OB52 đều phải transport như customizing thông thường**. Ghi **transport/task/change record** nếu có và readback ngay sau thay đổi.

### Bước 6 — Chạy positive test

Thực hiện chứng từ **POS-01** cân đối tại company C100, posting date 15/12/2026:

~~~text
Dr G/L 642100 – OPEX                        3.000.000 VND
    Cr G/L 335100 – Accrued liabilities     3.000.000 VND
Company Code: C100
Document Type: SA (giả định được cấu hình)
Posting Date: 15/12/2026
Document Date: 15/12/2026
Fiscal Period Expected: 12/2026
Reference: LAB-CR-FI-011-POS01
~~~

Kiểm **FI document number + company code + fiscal year**, posting date/period, G/L lines, số tiền và trạng thái **posted**, không chỉ message Success. Trong ví dụ, tổng debit **3.000.000** bằng tổng credit **3.000.000**. Nếu có currency type bổ sung, kiểm đúng giá trị theo loại tiền đã cấu hình; không suy ra từ số tiền VND duy nhất.

### Bước 7 — Chạy negative tests

Thử **NEG-01, NEG-02, NEG-03** theo cùng loại bút toán hợp lệ, **chỉ thay thông số dự định làm điều kiện từ chối**: ngày hoặc company code. Không cố ý làm mất G/L, thay đổi số tiền cho lệch Nợ/Có, thiếu master hoặc dùng user không có quyền nếu mục tiêu là test FI period control.

Mỗi ca phải lưu **full message/type/number nếu hiển thị**, và phải có bằng chứng **không phát sinh accounting document** (tra log, danh sách journal theo reference/test timestamp hoặc cơ chế được hỗ trợ). Nếu một bước save tạo parked document nhưng không post, phải phân biệt **parked vs posted**; kiểm acceptance theo trạng thái yêu cầu, không chỉ nhìn số chứng từ.

### Bước 8 — Chạy regression

Kiểm C100 tháng 11 vẫn hoạt động với test **REG-01**. Nếu rủi ro còn bao gồm invoice/MM/SD, mở rộng regression cho:

- **MM Invoice Verification/P2P:** FI accounting posting và kỳ theo hóa đơn; chú ý kỳ MM/GR có kiểm soát riêng.
- **SD Billing/O2C:** billing/accounting interface, billing date và posting date; không coi billing created = FI posted.
- **CO allocations/settlements:** posting period, controlling object và G/L liên quan khi áp dụng.
- **Background jobs/interfaces:** trạng thái, lịch chạy và quyền của technical users.

Các test này **không nằm trong năm dòng ví dụ chuẩn**; cần bổ sung nếu impact assessment xác định có nguy cơ. Không được nói “đã regression toàn hệ thống” chỉ từ một bút toán FI.

### Bước 9 — Đối chiếu, review và trình duyệt

Lập báo cáo **before → after → actual**, đính kèm test logs, exception, ảnh, FI document list, vận hành vùng ngoài phạm vi. Trình **Process Owner C100** xác nhận yêu cầu nghiệp vụ; FI Lead xác nhận hạch toán; QA xác nhận test; Change Manager quyết định triển khai theo chính sách.

### Bước 10 — Bảo vệ trước hội đồng

Trình bày theo logic: **vấn đề → căn cứ → thiết kế → delta → positive → negative → regression → ngoại lệ → chữ ký**. Nếu người thẩm định yêu cầu “Nếu ngày 10/01/2027 vẫn post được thì sao?”, lập tức đưa **NEG-01 với message và đối chứng không có FI document**, thay vì trả lời “vì em chỉ mở tháng 12”.

## 7. Ca từ chối: không chỉ là một thông báo đỏ

### 7.1. Thế nào là rejection test đạt?

Một negative test hợp lệ có **dữ liệu nền đúng**, chỉ **một điều kiện không thỏa** và có kết quả mong đợi rõ ràng. Ví dụ NEG-01 thử 10/01/2027 sau khi chỉ mở 11–12/2026; tất cả G/L, company, số tiền và quyền user đều hợp lệ. Khi đó việc post bị chặn bởi **kiểm soát kỳ** là bằng chứng thích hợp.

Điều kiện PASS:

1. Giao dịch bị từ chối **đúng nguyên nhân** như thiết kế.
2. Có **message details** và ngữ cảnh đủ truy vết.
3. Không có accounting document **posted** phát sinh do lần thử.
4. Không tạo thay đổi phụ ở company/version/kỳ khác.
5. Kết quả được tester độc lập hoặc reviewer xác nhận theo quy trình.

**Nếu đã có FI document** thì test phải bị ghi FAIL dù giao diện xuất hiện message error ở một bước sau đó; kiểm tình huống commit/partial processing trước khi thử lại.

### 7.2. Phân biệt loại từ chối

| Tình huống | Đối tượng kiểm chính | Có phải bằng chứng cho kỳ FI không? |
|---|---|---|
| C100 posting 10/01/2027, kỳ đóng | Period variant/rule | **Có**, nếu long text xác nhận period check |
| C200 posting 15/12/2026, variant khác còn đóng | Scope company/variant | **Có**, nếu các điều kiện khác giống ca dương |
| C100 posting 15/10/2026 | Tháng trước ngoài khoảng | **Có**, nếu kỳ 10 thật sự đóng |
| G/L 642100 chưa mở tại company C100 | Master G/L | **Không**: reject do master, không xác nhận period rule |
| Tổng debit 3 triệu, credit 2 triệu | Balanced document | **Không**: reject do chứng từ không cân |
| User thiếu quyền post | Authorization | **Không**: reject do phân quyền |
| MM goods movement bị chặn do MM period | MM inventory posting period | **Không trực tiếp**: FI và MM có kiểm soát khác nhau |
| Billing có status chưa chuyển FI | SD/FI integration/account determination | **Chưa đủ**: cần tìm nguyên nhân cụ thể |

Từ đây rút ra quy tắc quan trọng của hồ sơ tư vấn: **từ chối đúng do sai quy tắc cần test** khác với **từ chối vì một lỗi tình cờ**. Một test case chỉ PASS khi người kiểm tra đã loại các nguyên nhân gây nhiễu.

### 7.3. Mẫu nhật ký ca từ chối

~~~text
Test ID       : NEG-01
Change ID     : CR-FI-2026-011
Environment   : QAS / Client 210
Scenario      : C100 / FI SA / 10-Jan-2027
Input         : Debit 642100 3,000,000; Credit 335100 3,000,000 VND
Preconditions : Valid G/L and posting role; ZP10 readback 11–12/2026
Expected      : Reject posting due to closed 01/2027 period
Observed      : Error message [fill exact class/no/text in actual run]
Posted FI Doc : NONE, verified using approved journal lookup
Timestamp     : [actual date/time/time zone]
Evidence      : EV-11 (message) + EV-11B (document search result)
Tester        : [name/role]
Reviewer      : [name/role]
Result        : PASS only after confirming the rejection cause
~~~

Mẫu sử dụng placeholder trong dấu ngoặc vuông; khi làm thật phải **điền chứng cứ**, không sao chép nguyên “Observed: Error message” rồi cho PASS.

## 8. Tính giá trị và đối chiếu chứng từ sau thay đổi

### 8.1. Bảng bút toán minh họa

Với **POS-01**, sau khi post thành công:

| Company | Kỳ | G/L | Debit VND | Credit VND | Net theo dấu Nợ (+), Có (−) |
|---|---|---|---:|---:|---:|
| C100 | 12/2026 | 642100 | 3.000.000 | 0 | +3.000.000 |
| C100 | 12/2026 | 335100 | 0 | 3.000.000 | −3.000.000 |
| **Tổng bút toán POS-01** | | | **3.000.000** | **3.000.000** | **0** |

Nếu NEG-01/NEG-02/NEG-03 đúng kỳ vọng, số **bút toán FI đã post** do ba test này bằng **0**. Khi đó tổng giá trị phát sinh do **POS-01** trong ví dụ là debit 3 triệu, credit 3 triệu; nếu đã chạy **REG-01**, nó là một chứng từ test **riêng** và phải được tính riêng. Không gộp số test documents và dùng một con số “net bằng 0” để tuyên bố không có posting; **bút toán cân đối luôn có thể có net bằng 0 mà vẫn làm thay đổi sổ cái**.

### 8.2. Gói đối chiếu tối thiểu

~~~text
POS-01:
  Expected FI documents posted : 1
  Actual FI documents posted   : 1
  Company / period             : C100 / 12-2026
  Debit total                  : 3,000,000 VND
  Credit total                 : 3,000,000 VND
  Document reference           : LAB-CR-FI-011-POS01

NEG-01 + NEG-02 + NEG-03:
  Expected FI documents posted : 0
  Actual FI documents posted   : 0
  Evidence                     : detailed messages + journal search/log

REG-01 (nếu thực hiện):
  Expected FI documents posted : 1 riêng biệt ở C100 / 11-2026
  Actual FI documents posted   : kiểm chứng riêng, không gộp POS-01
~~~

Ngoài số dư Nợ/Có, kiểm thêm **document type, posting date, document date, fiscal year, cost center/profit center nếu phát sinh, currency type và ledger** theo thiết kế kế toán. Đối chiếu với FI journal/line items bằng bộ lọc chính xác thay vì chỉ cộng số từ báo cáo không ghi phạm vi.

### 8.3. Điều gì xảy ra nếu có chứng từ ngoài phạm vi?

Nếu NEG-02 tạo FI document tại C200:

1. Dừng kết luận PASS; kiểm C200 có thật sự dùng ZP20 không, có bị ảnh hưởng bởi rule cùng key hay không.
2. Xác minh data condition: account type, period interval, fiscal year và quyền user.
3. Kiểm FI document ID, trạng thái, bút toán và tác động vào báo cáo.
4. Lập defect có severity phù hợp, owner và phương án correction/reversal nếu được phê duyệt.
5. Bổ sung test cho tất cả company code dùng chung period variant thực tế; không chỉ chỉnh ảnh để che lỗi.

**Chứng từ sai đã post không tự bị xóa khi đổi lại cấu hình.** Reversal hoặc correction là nghiệp vụ riêng và phải tuân thủ kỳ, quyền, quy trình kiểm soát.

## 9. Bảng liên kết giữa yêu cầu, thay đổi và bằng chứng

| Requirement | Config rule | Test | Bằng chứng | Người xác nhận |
|---|---|---|---|---|
| BR-FI-011: C100 mở 12/2026 | CFG-02 | POS-01 | EV-02, EV-10, journal reference | C100 Finance Owner |
| Không mở 01/2027 | CFG-02/03 | NEG-01 | EV-11 + kiểm không có FI doc | C100 Finance Owner |
| Không ảnh hưởng C200 | CFG-04/05 | NEG-02 | EV-03, EV-12 + doc search | C200 Key User, C100 Process Owner |
| Không mở tháng 10/2026 | CFG-02 | NEG-03 | EV-13 + doc search | FI QA |
| Giữ khả năng ghi 11/2026 | CFG-02 | REG-01 | EV-14 + document list | FI QA |
| Không thay chart/G/L/master | CFG-06/07/08 | Config readback + FI lines | EV-04/05/06, EV-10 | FI Functional Lead |
| Bản thay đổi có kiểm soát | CR-FI-2026-011 | Transport/cutover check | Change log, import evidence, smoke test | Change Manager |

Trong hồ sơ thật, mỗi EV phải có **đường dẫn kho chứng cứ có phân quyền**, tên file dễ truy, hash/version khi chính sách yêu cầu, thời điểm thu thập và mô tả phạm vi. Không được suy diễn rằng một ảnh thuộc cùng QAS/client với test khác chỉ vì chúng có cùng màu giao diện.

## 10. Xác nhận của chủ quy trình: nội dung chấp nhận và giới hạn

### 10.1. Ai ký gì?

| Vai trò | Trách nhiệm trong ca lab | Không nên làm |
|---|---|---|
| **Process Owner / Finance C100** | Phê duyệt quy tắc nghiệp vụ, kết quả UAT, vùng được phép mở, kỳ hiệu lực | Ký thay bộ phận kỹ thuật về transport code |
| **FI Functional Consultant** | Mô tả rule, kiểm khóa config, bằng chứng FI và tác động | Tự thay đổi phạm vi đã được duyệt |
| **FI Lead / Controller** | Xác nhận G/L, kỳ, loại chứng từ, accounting impact và các ngoại lệ | Cho qua sai lệch chỉ vì bút toán cân |
| **Key User / Tester** | Chạy ca dương/âm, ghi actual và chứng từ, phản hồi lỗi | Ghi PASS mà chưa chạy |
| **QA / Test Manager** | Kiểm coverage, severity, defect closure, traceability | Thay Process Owner chấp thuận rủi ro nghiệp vụ |
| **Basis/Change Manager** | Kiểm transport, window, rollback plan, quyền triển khai | Quyết định luật kế toán hoặc chấp nhận kỳ thay Finance |
| **Security Owner** | Xác nhận role/authorization, separation of duties | Cấp quyền rộng để sửa lỗi test một cách tùy tiện |

Một chữ ký UAT **không tự động cho phép import production**. Cần phân biệt ba quyết định: **thiết kế được duyệt**, **kết quả nghiệp vụ được chấp nhận**, **triển khai production được phép**.

### 10.2. Mẫu biên bản xác nhận

~~~text
UAT SIGN-OFF / PROCESS OWNER CONFIRMATION

Change ID             : CR-FI-2026-011
Requirement           : BR-FI-011
System / Client       : QAS / 210
Design revision       : [revision, approved date]
Test execution period : [date/time range]
Configuration change  : ZP10, type +, period 11/2026 only
                        -> period 11–12/2026

Verified positive     : POS-01 – C100 December posting – PASS
Verified rejection    : NEG-01 – C100 January – PASS
                        NEG-02 – C200 December – PASS
                        NEG-03 – C100 October – PASS
Regression            : REG-01 – C100 November – PASS
Open defects          : [list, severity, disposition]
Business exceptions   : [none or accepted with rationale]

Decision:
 [ ] ACCEPTED FOR UAT – đúng phạm vi và kết quả mong đợi
 [ ] ACCEPTED WITH CONDITIONS – ghi điều kiện và hạn xử lý
 [ ] REJECTED – không đủ điều kiện dùng

Process Owner C100    : [name/role/signature/date]
FI Lead/Controller    : [name/role/signature/date]
QA Witness            : [name/role/signature/date]
Next gate             : Production change approval riêng
Evidence reference    : [dossier ID / repository / version]
~~~

**Điểm bắt buộc:** chỉ dùng mẫu như một **form cần điền sau khi test**. Các dòng “PASS” trong ví dụ là mục tiêu giả định, không phải xác nhận đã chạy một hệ thống thật. Không tạo tên hoặc chữ ký cá nhân không tồn tại.

### 10.3. Khi chủ quy trình từ chối ký

Nguyên nhân thường thấy: thiếu negative test, chưa chứng minh C200 không bị ảnh hưởng, chưa rõ user/role, không biết số chứng từ đã post, có open defects chưa xử lý hoặc phạm vi thực tế khác thiết kế. Khi đó:

1. Ghi quyết định **REJECTED / RETURN FOR EVIDENCE**, không thay bằng “chưa xem”.
2. Nêu chính xác phần chưa đạt và trách nhiệm xử lý.
3. Bổ sung test hoặc thiết kế, chạy lại trong QAS, lưu version mới.
4. Chỉ gửi ký lại sau khi người thẩm định có thể kiểm chứng kết quả thực.

Không đổi “expected” theo “actual” chỉ để giảm lỗi. Nếu yêu cầu nghiệp vụ thay đổi, cần **change request/version mới và phê duyệt mới**.

## 11. Câu hỏi phản biện khi bảo vệ hồ sơ

### 11.1. “Làm sao biết đúng công ty được mở?”

Không chỉ nhìn biến thể ZP10. Trình bảng assignment company code → period variant, chứng cứ không có company code ngoài ý định dùng chung variant, và **NEG-02** ở công ty đối chứng. Nếu phát hiện C300 cũng dùng ZP10, mở tháng 12 có thể ảnh hưởng C300; phải mở rộng scope hoặc sửa thiết kế **trước** go-live.

### 11.2. “Tại sao không chỉ dùng screenshot của OB52?”

Ảnh chứng minh một giá trị hiện tại, không chứng minh **trạng thái FI posting**. Cần:

- Positive FI accounting document ở C100/12/2026;
- Negative test ở C100/01/2027 và C200/12/2026;
- Cặp debit/credit, currency, period và reference;
- Dòng old/new có key đầy đủ, ngày giờ và test environment.

### 11.3. “Nếu chứng từ tháng 12 bị chặn thì đổi posting date sang 11 được không?”

**Không**, nếu thay ngày chỉ để vượt kiểm soát kỳ. Posting date quyết định kỳ FI theo fiscal year variant; đổi ngày có thể làm sai cut-off, tax reporting và exchange-rate logic. Phải xác nhận **ngày nghiệp vụ đúng** và quyền mở kỳ bởi Finance, không chỉnh số liệu giao dịch để ép test thành công.

### 11.4. “Nếu thông báo thành công nhưng không có journal entry?”

Ghi **FAIL hoặc BLOCKED** tùy tình huống; kiểm document status, update log, accounting interface, company/fiscal year/reference và hệ thống đích. Một success ở bước save hoặc submit không chắc chứng minh accounting document đã post.

### 11.5. “Nếu một bút toán Nợ/Có bằng nhau thì sao cần đối chiếu?”

Bút toán cân không bảo đảm **company code, fiscal period, G/L, cost center, profit center, tax/currency** đúng. Một bút toán sai account vẫn có thể cân; một posting ngoài kỳ vẫn có debit = credit. Hồ sơ phải đối chiếu **đúng chỉ tiêu và ngữ cảnh**.

### 11.6. “Ai có quyền ký GO?”

Process Owner xác nhận **business acceptance**, nhưng quyền production deploy thuộc quy trình quản lý thay đổi riêng, thường có các bước phê duyệt IT/Finance/Security. Nếu chứng từ thử nghiệm hoặc rủi ro phạm vi còn mở, **không tự chuyển từ UAT PASS sang production GO**.

### 11.7. “Nếu chạy lại hoặc rollback thì sao?”

Readback và smoke test phải chạy lại sau import theo runbook. **Rollback config** không tự hoàn tác FI documents đã ghi; mọi chứng từ phát sinh phải được đánh giá/reverse hoặc xử lý theo nghiệp vụ hợp lệ, có owner và kỳ kế toán. Hồ sơ phải tách **rollback cấu hình, reversal chứng từ và báo cáo hậu kiểm**.

## 12. Negative tests trong các lab SAP khác

Tư duy “ca từ chối” áp dụng cả MM, SD, PP, FI/CO và logistics, nhưng không dùng **cùng một rule** cho mọi phân hệ.

| Phân hệ | Ví dụ positive test | Ca từ chối phải thử | Bằng chứng xác nhận |
|---|---|---|---|
| **FI Posting Period** | Post bút toán đúng kỳ mở | Post vào kỳ đóng/company không thuộc scope | Message, không có posted FI doc, period config |
| **MM Goods Receipt** | Nhận đúng lượng PO trong tolerance | Nhận vượt tolerance khi không được phép | PO history, movement status, log, không có GR mới |
| **MM Invoice Verification** | Invoice khớp PO/GR | Invoice vượt tolerance cần block theo chính sách | Invoice blocking status, PO history, FI accounting nếu có |
| **SD Billing** | Billing được chuyển FI đúng tài khoản | Thiếu tổ hợp account determination thuộc ca âm | Billing accounting status, error details, không có FI doc |
| **PP Production Issue** | GI đúng vật tư, order và SLoc | Thiếu unrestricted stock trong điều kiện không cho negative stock | Stock category, order, material docs |
| **Tax/FX** | Thuế và tỷ giá theo công ty/ngày đúng | Đối tác hoặc country không hợp lệ, cặp tiền/rate thiếu | Tax/rate details, document/local amounts và message |
| **CO Posting/Settlement** | Đúng cost object/receiver được duyệt | Cost object bị block/closed hoặc settlement receiver không hợp lệ | Order status, CO/FI line, message |
| **EWM/Integration** | Task/message đã xử lý và ERP posting tương ứng | Queue lỗi hoặc dữ liệu không hợp lệ cần bị chặn | Application log, queue, document ở hệ đích |

**Không nhất thiết ca từ chối phải hiện message type E.** Một số nghiệp vụ có **blocked document, held/parked status, workflow rejection hoặc warning cần chấp thuận**. Kết quả mong đợi phải được định nghĩa chính xác theo thiết kế; ví dụ MIRO có thể post invoice nhưng block payment trong các trường hợp tolerance, nên “không có FI document” không phải tiêu chí âm đúng cho **mọi** invoice variance.

## 13. Kịch bản kiểm thử tối thiểu để nghiệm thu hồ sơ

| Test ID | Nhóm | Mục tiêu | Tiêu chí PASS |
|---|---|---|---|
| **BAS-01** | Before | C100 12/2026 chưa được mở | Baseline message đúng nguyên nhân, không post |
| **CFG-01** | Config | ZP10 chỉ tăng kỳ cuối từ 11 lên 12/2026 | Old/new/readback đầy đủ key |
| **CFG-02** | Scope | ZP20 và assignments không đổi | Truy được config của C200 và related companies |
| **POS-01** | Positive | C100 12/2026, cân Nợ/Có | Một FI document ở đúng kỳ, 3 triệu Nợ = 3 triệu Có |
| **NEG-01** | Rejection | C100 01/2027 | Từ chối bởi period rule, không có FI posted |
| **NEG-02** | Rejection | C200 12/2026 | C200 giữ kỳ đóng, không có FI posted |
| **NEG-03** | Rejection | C100 10/2026 | Không bị mở nhầm kỳ 10 |
| **REG-01** | Regression | C100 11/2026 | Vẫn post đúng theo rule cũ |
| **SEC-01** | Security | User không có quyền duy trì config | Không thể thay control theo role policy; không dùng làm bằng chứng kỳ FI |
| **DEP-01** | Dependency | Các company cùng period variant | Scope và ảnh hưởng được chốt/duyệt |
| **INT-01** | Integration | Nếu có FI posting tự động hoặc interface | Không phát sinh ngoài phạm vi, status và journal đúng |
| **DOC-01** | Evidence | Số chứng từ test và message logs | Document IDs/timestamps đủ và không trùng |
| **SIGN-01** | Governance | Process Owner review | Có chấp nhận/từ chối rõ và điều kiện |
| **CUT-01** | Cutover | Runbook, smoke test, fallback | Có owner và quyết định go/no-go độc lập |

**Không tự đặt mọi test thành PASS trong hồ sơ thực.** Dòng có phụ thuộc chưa được giải quyết phải thể hiện **OPEN/NOT RUN/BLOCKED/FAIL** phù hợp với quy tắc đánh giá của doanh nghiệp.

## 14. Kiểm soát thay đổi và bảo vệ hồ sơ trước/sau cutover

### 14.1. Phải giữ ba mốc dữ liệu

1. **Before snapshot:** trước khi sửa cấu hình; gồm key, các dòng liên quan và tài liệu nghiệp vụ.
2. **After-QAS snapshot:** sau thay đổi trong QAS và khi test xong; gồm result logs, FI documents và reviewer.
3. **After-deployment snapshot:** chỉ có nếu được duyệt triển khai; đọc lại môi trường đích, smoke test đã được cho phép và đối chiếu kỳ/đơn vị.

Không đổi nhãn QAS thành PRD hoặc tái dùng số FI document thử nghiệm như chứng từ production. Nếu hồ sơ đã sign-off revision 1 nhưng sau đó đổi config revision 2, phải đánh giá **bắt buộc test/review lại những phần bị ảnh hưởng**.

### 14.2. Quy trình go/no-go

~~~mermaid
flowchart TD
    A["BR approved và baseline đủ"] --> B["Before/After config được duyệt"]
    B --> C["QAS tests: positive, negative, regression"]
    C --> D{"Có blocker nghiêm trọng?"}
    D -- "Có" --> E["No-go, sửa lỗi và retest"]
    E --> C
    D -- "Không" --> F["Process Owner ký UAT"]
    F --> G["Change approval, cutover và rollback readiness"]
    G --> H{"Được phép triển khai?"}
    H -- "Không" --> I["Giữ nguyên production"]
    H -- "Có" --> J["Triển khai theo window đã duyệt"]
    J --> K["Readback, smoke test, monitor và hậu kiểm"]
~~~

**NO-GO ngay** khi test NEG-01 chứng minh tháng 01/2027 cũng được post dù yêu cầu chặn; khi C200 chịu tác động ngoài phạm vi; khi Process Owner chưa duyệt; khi báo cáo evidence không truy được version/system; hoặc chưa có xử lý cho bút toán có thể phát sinh sau thay đổi.

### 14.3. Phản ứng nếu phát hiện kết quả sai

Nếu xuất hiện lỗi sau khi đổi config:

- **Dừng thêm giao dịch** có nguy cơ, ghi timestamp, affected document IDs và scope.
- Phân biệt lỗi rule, master, authorization, fiscal year variant, interface và dữ liệu đầu vào.
- Xem có chứng từ posted không; tránh chạy lặp khiến số liệu nhân đôi.
- Trình Finance/Change Manager phương án **khôi phục config** và **xử lý chứng từ thực**.
- Cập nhật defect log, chứng cứ điều chỉnh, retest và sign-off mới khi cần.

Không chỉnh trực tiếp bảng FI/MM/SD/CO, không sửa posting date để đi vòng kiểm soát và không tự mở kỳ sản xuất khi chưa được phê duyệt.

## 15. Lỗi thường gặp khi “bảo vệ” nhưng chưa có hồ sơ mạnh

| Dấu hiệu | Vì sao chưa đủ? | Cần bổ sung |
|---|---|---|
| “Đã sửa và save thành công” | Không chứng minh đúng key hoặc tác động nghiệp vụ | Readback old/new, process posting |
| “Ảnh trước và ảnh sau trông khác nhau” | Có thể khác system/client/variant | Metadata, key, time và change ID |
| “Mỗi ca có screenshot xanh” | Không chứng minh rejection; có thể không có FI document | Negative test và log |
| “Có error khi post tháng 01” | Error có thể do G/L hoặc quyền | Long text và loại trừ nguyên nhân gây nhiễu |
| “Thấy số document rồi nên PASS” | Document có thể parked, khác company/kỳ | Accounting status và journal line |
| “Tổng Nợ/Có bằng 0” | Sai G/L hoặc sai kỳ vẫn có thể cân | G/L, company, posting date, cost object |
| “Process Owner đồng ý bằng miệng” | Không có phạm vi/phiên bản được duyệt | Sign-off có revision, evidence, điều kiện |
| “Không chạy lại regression vì test mới PASS” | Rule có thể làm hỏng kỳ cũ/công ty khác | REG-01 và negative ngoài scope |
| “Transport OK nên Go-live” | Technical success khác business approval | UAT sign-off + change gate |
| “Rollback là trở lại giá trị cũ” | Chứng từ đã post không tự biến mất | Reversal/correction plan có owner |

## 16. Bài tập cá nhân: chuẩn bị hồ sơ phản biện độc lập

**Tình huống bài tập tách biệt với ca C100/C200**, không cộng các khoản tiền hai ca. Một công ty **C300**, local currency **VND**, được gán posting period variant **ZP30**. Company đối chứng **C400** dùng variant riêng **ZP40**. Cả hai dùng năm tài chính dương lịch; các G/L thử nghiệm active và quyền posting hợp lệ trong QAS. Theo thiết kế mẫu, account type **+** áp dụng cho các G/L thử nghiệm và không có account range khác chi phối.

- **BEFORE:** ZP30 mở **09/2026 đến 09/2026**; ZP40 cũng mở 09/2026 đến 09/2026.
- **CHANGE REQUEST:** mở thêm **10/2026** cho C300, vẫn không cho post **11/2026**; C400 không thay đổi.
- **AFTER mong đợi:** ZP30 mở **09/2026 đến 10/2026**; ZP40 giữ nguyên.
- Bút toán thử tại C300 ngày **15/10/2026**: Nợ G/L **642200** chi phí **8.000.000 VND**, Có G/L **335200** chi phí phải trả **8.000.000 VND**.
- Các ca âm có cùng loại chứng từ và số tiền hợp lệ: C300 ngày **15/11/2026**, C400 ngày **15/10/2026**, C300 ngày **15/08/2026**.
- Kết quả tình huống giả định: positive test C300 tháng 10 đã post đúng một chứng từ; cả ba ca âm đều bị từ chối **do posting period**; chưa có xác nhận của Process Owner.

**Yêu cầu thực hành:**

1. Lập bảng tối thiểu **bốn dòng** mô tả old/new cho period variant, phạm vi company và các giá trị không thay đổi.
2. Viết một test dương, ba test âm với điều kiện tiên quyết và kết quả mong đợi.
3. Tính tổng debit, credit và net của chứng từ dương; số posted FI documents kỳ vọng từ ba ca âm là bao nhiêu?
4. Đề xuất **năm bằng chứng** tối thiểu để người khác tái kiểm kết quả.
5. Nếu một ca âm bị từ chối vì G/L 642200 chưa mở tại company code, có được kết luận test kỳ FI PASS không?
6. Hồ sơ có thể ghi **UAT ACCEPTED** và **PRODUCTION GO** ngay khi chưa có Process Owner sign-off không? Phân biệt hai quyết định.
7. Nếu C500 cũng sử dụng ZP30 nhưng không nằm trong yêu cầu, cần xử lý vấn đề gì trước triển khai?

<details>
<summary>Đáp án tự đối chiếu</summary>

**1. Bảng old/new:**

| Rule | BEFORE | AFTER | Nhận xét |
|---|---|---|---|
| C300 → period variant | ZP30 | ZP30 | Assignment giữ nguyên |
| ZP30, type +, interval 1 | 09–09/2026 | **09–10/2026** | Chỉ mở thêm kỳ 10 |
| C400 → period variant | ZP40 | ZP40 | Company đối chứng không đổi |
| ZP40, type +, interval 1 | 09–09/2026 | 09–09/2026 | Không mở tháng 10 |
| ZP30, interval bổ sung/special periods | Không mở | Không đổi | Chỉ PASS nếu readback xác nhận |

**2. Tests:** POS-C300-10: C300 15/10/2026 **được post**. NEG-C300-11: C300 15/11/2026 **bị từ chối do kỳ chưa mở**. NEG-C400-10: C400 15/10/2026 **bị từ chối**, chứng minh không ảnh hưởng company khác. NEG-C300-08: C300 15/08/2026 **bị từ chối**, chứng minh không mở sai kỳ trước. Các test phải giữ G/L, document type và điều kiện quyền hợp lệ, chỉ thay company/date theo mục tiêu.

**3. Giá trị:** debit = **8.000.000 VND**, credit = **8.000.000 VND**, net = **0 VND**. Positive test có **1 FI document posted** đúng C300/10/2026. Ba negative tests có **0 FI document posted**.

**4. Năm bằng chứng:** (i) yêu cầu BR/change ID và scope đã duyệt, (ii) config old/new readback có key QAS/client/variant/account type, (iii) FI journal của positive test có document ID/fiscal year và debit/credit, (iv) full message và bằng chứng không có posted document của ba ca âm, (v) test matrix + execution log và evidence IDs. Có thể bổ sung assignment map ZP30/ZP40, transport, rủi ro C500 và sign-off.

**5. Không.** Đây là lỗi master/account extension, không xác nhận period rule. Phải sửa tiền đề test trong QAS theo quy trình rồi chạy lại với master hợp lệ.

**6. Không.** Người kiểm thử có thể ghi “Technical/Functional test executed” và kết quả dự kiến, nhưng **UAT ACCEPTED** cần Process Owner xác nhận. Quyền **PRODUCTION GO** còn đòi change authority, impact/rollback và các điều kiện khác; hai quyết định độc lập.

**7.** Phải xác minh C500 có thật sự dùng ZP30, yêu cầu có cho phép ảnh hưởng C500 không, đánh giá open postings, quyền và mức rủi ro. Nếu không thể thay đổi phạm vi, cần điều chỉnh thiết kế/variant assignment theo phê duyệt hoặc **NO-GO**, không âm thầm mở kỳ cho C500.

</details>

## 17. Checklist bàn giao cuối cùng

| Điều kiện nghiệm thu | Bằng chứng phải có |
|---|---|
| Yêu cầu có Process Owner và phạm vi | BR ID, business objective, approval |
| Cấu hình có key, giá trị trước/sau | Config matrix, system/client, type/range/variant |
| Phạm vi không lan ra các company khác | Variant assignments và negative test |
| Positive test tạo đúng chứng từ | Journal ID, fiscal year/company, line items và amount |
| Rejection test bị chặn đúng nguyên nhân | Message detail, không có posted FI document |
| Regression vẫn chạy được | Ca kỳ cũ/company hợp lệ và document evidence |
| Dữ liệu chủ và quyền đã kiểm | G/L, role, fiscal year variant, account range |
| Các phân hệ liên quan được đánh giá | MM period, SD billing, CO, interface nếu có |
| Không có chứng từ test trùng hoặc sai | Test reference, document search, reconciliation |
| Các defects có disposition | Severity, owner, retest hoặc approved exception |
| Tài liệu có version và truy xuất được | Change ID, test run, evidence index, timestamp |
| Process Owner ký đúng kết quả | UAT sign-off có phạm vi, điều kiện và thời gian |
| Production deploy có gate riêng | Change approval, cutover, rollback và smoke test |
| Hậu kiểm có chủ sở hữu | Report comparison, incident channel, closure |

## 18. Ghi nhớ và nguồn tra cứu

**Hồ sơ tư vấn mạnh không chỉ chứng minh “hệ thống cho phép điều cần cho phép”, mà còn chứng minh “hệ thống từ chối điều cần từ chối”.** Bảng old/new cho biết đã sửa gì; positive test cho biết thay đổi hoạt động; negative test chứng minh ranh giới không bị mở rộng; regression chứng minh không làm hỏng phần cũ; FI/document evidence chứng minh kết quả thực; **xác nhận của chủ quy trình** biến kết quả kiểm thử thành quyết định nghiệp vụ có trách nhiệm. Mọi kết luận phải gắn đúng system, company, variant, fiscal period, test ID và revision.

Tra cứu **SAP Help Portal** tại https://help.sap.com theo phiên bản sử dụng, với các chủ đề *Posting Periods in Financial Accounting*, *Posting Period Variants and Account Types*, *Company Code and Fiscal Year Variant*, *Manage Journal Entries*, *Document Posting and Reversal*, *Change and Transport System*, *Authorization Concepts*, *Purchase Order History and Invoice Verification*, *Sales Billing Accounting Interface* và *Integration Monitoring*. Khi sử dụng SAP S/4HANA Cloud hoặc hệ thống có quy trình duy trì period riêng, dùng tài liệu/ứng dụng dành cho edition đó. Quy trình lab không thay thế phân quyền kế toán, phê duyệt UAT hoặc quản trị thay đổi tại doanh nghiệp.
