# Quản lý tài liệu cấu hình cùng bằng chứng kiểm thử

## 1. Tài liệu và bằng chứng phải trả lời cùng một câu hỏi

Một tài liệu cấu hình mô tả giải pháp cần được thiết lập ra sao. Một bộ bằng chứng kiểm thử cho thấy giải pháp thực tế đã hoạt động thế nào trên một môi trường, phiên bản và bộ dữ liệu cụ thể. Nếu hai phần không liên kết, người đọc khó biết kết quả kiểm thử đang chứng minh cấu hình nào.

**Quản lý cùng nhau** không nhất thiết là nhét mọi ảnh vào một tệp. Điều cần giữ là quan hệ có thể truy vết giữa yêu cầu, phiên bản cấu hình, ca kiểm thử, lần thực thi, chứng từ, lỗi và kết quả kiểm tra lại.

Trong **SAP_FUNCTIONAL**, một thay đổi có thể tác động tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất hoặc logistics. Bằng chứng cần nối dữ liệu chủ, chứng từ và bút toán trong phạm vi ảnh hưởng. Một màn hình cấu hình đúng chưa chứng minh kết quả nghiệp vụ; một thông báo thành công chưa chứng minh đã ghi đúng tài khoản hoặc đối tượng.

Sau bài này, người học có thể tổ chức một bộ hồ sơ gọn, quản lý phiên bản và trạng thái, lưu bằng chứng đúng ngữ cảnh và bàn giao kết quả mà người khác có thể kiểm tra độc lập.

## 2. Phân biệt các loại tài liệu và hồ sơ

| Loại | Nội dung chính | Câu hỏi người đọc cần trả lời |
|---|---|---|
| Yêu cầu và tiêu chí chấp nhận | Mục tiêu, quy tắc, phạm vi và ngoại lệ | Vì sao cần thay đổi, kết quả nào được chấp nhận? |
| Thiết kế và tài liệu cấu hình | Cách đáp ứng, khóa, giá trị, quan hệ, phụ thuộc và cơ chế chuyển | Cần thiết lập những gì và ở đâu? |
| Test case | Tiền điều kiện, dữ liệu, bước và kết quả mong đợi | Sẽ kiểm tra điều gì và bằng cách nào? |
| Test run | Một lần thực hiện test case trong ngữ cảnh cụ thể | Đã thực hiện khi nào, trên bản nào, kết quả thật ra sao? |
| Bằng chứng | Ảnh, tệp, log, chứng từ hoặc kết quả đối chiếu | Dữ kiện nào hỗ trợ kết luận? |
| Defect | Sai lệch đã quan sát và quá trình xử lý | Điều gì chưa đúng, ai xử lý và kiểm tra lại thế nào? |
| Hồ sơ bàn giao | Phạm vi đủ điều kiện, giới hạn và phần còn mở | Người nhận có thể dùng hoặc tiếp tục việc gì? |

Test case và test run không phải một đối tượng. Cùng một kịch bản có thể được chạy nhiều lần, trên nhiều môi trường hoặc phiên bản. Nếu chỉ có một cột “kết quả” bị ghi đè, lịch sử rất dễ mất.

## 3. Xây chuỗi truy vết đủ ngắn để sử dụng

```mermaid
flowchart LR
    R[Yêu cầu và tiêu chí] --> C[Phiên bản cấu hình]
    C --> T[Test case]
    T --> X[Test run]
    X --> E[Bằng chứng và chứng từ]
    X --> D[Defect nếu có]
    D --> F[Phiên bản sửa]
    F --> Y[Test run kiểm tra lại]
    Y --> A[Đánh giá sẵn sàng và bàn giao]
```

Mỗi liên kết phải có ý nghĩa cụ thể. “Liên quan dự án A” quá rộng để chứng minh một yêu cầu đã được kiểm. Nên chỉ ra tiêu chí nào được ca nào bao phủ, ca chạy trên bản cấu hình nào và bằng chứng nào xác nhận từng kết quả quan trọng.

Một bảng truy vết có thể đơn giản như sau:

| Yêu cầu | Tài liệu cấu hình | Test case | Lần chạy và môi trường | Bằng chứng | Lỗi hoặc kết luận |
|---|---|---|---|---|---|
| REQ-017 | CFG-017 v1.0 | TC-017-01 | RUN-01, môi trường thử | EV-01 đến EV-04 | DEF-017-01 |
| REQ-017 | CFG-017 v1.1 | TC-017-01 | RUN-02, môi trường thử | EV-05 đến EV-08 | Đạt sau sửa trong phạm vi ca |
| REQ-017, vùng ảnh hưởng | CFG-017 v1.1 | TC-017-02 | RUN-03, môi trường thử | EV-09 | Hồi quy đạt |

Các mã là minh họa. Dự án có thể dùng ID của công cụ thay vì tự tạo mã, miễn là liên kết ổn định và người tiếp nhận truy cập được.

## 4. Chọn nơi quản lý theo khả năng dự án

### 4.1. Một nguồn quản lý chính cho mỗi loại nội dung

Có thể dùng SAP Cloud ALM, hệ thống quản lý kiểm thử khác hoặc kho tài liệu của dự án. Không bắt buộc mọi nhóm sử dụng một sản phẩm duy nhất, nhưng cần xác định nơi giữ phiên bản có thẩm quyền và cách liên kết.

Ví dụ, tài liệu cấu hình ở kho tài liệu, test run ở công cụ kiểm thử và ảnh/log đính kèm từng lần chạy. Bảng truy vết trỏ tới đúng phiên bản, thay vì sao chép nhiều bản không còn đồng bộ.

Tránh các tình huống:

- Có ba tệp cùng tên nhưng không biết bản nào đã được kiểm thử.
- Bản gửi qua trao đổi cá nhân khác bản nhóm vận hành đang đọc.
- Liên kết chỉ mở được với người tạo hoặc trỏ vào thư mục tạm đã bị dọn.
- Một ảnh được dùng cho nhiều lần chạy mà không xác định nguồn.

### 4.2. SAP Cloud ALM là một cách triển khai

SAP Cloud ALM hỗ trợ chuẩn bị ca thủ công hoặc tự động và liên kết ca với yêu cầu, user story hoặc các đối tượng liên quan trong phạm vi công cụ. [SAP Help — Test Preparation](https://help.sap.com/docs/cloud-alm/applicationhelp/test-preparation).

Công cụ có thể hỗ trợ liên kết tài liệu và yêu cầu bằng chứng cho hành động kiểm thử. Tuy nhiên, việc tạo liên kết kỹ thuật không tự chứng minh nội dung ca bao phủ đúng tiêu chí. Người thiết kế vẫn phải xác định dữ liệu và kết quả mong đợi. [SAP Help — Test Preparation Concepts](https://help.sap.com/docs/cloud-alm/applicationhelp/test-preparation-concepts).

Nếu không dùng SAP Cloud ALM, vẫn cần giữ các quan hệ tương đương trong bảng hoặc công cụ được dự án chọn. Không đánh đồng thiếu công cụ chuyên dụng với không thể quản lý bằng chứng có hệ thống.

## 5. Phiên bản cấu hình phải là căn cứ của lần kiểm thử

### 5.1. Tài liệu cấu hình cần có gì?

Một tài liệu phục vụ kiểm thử nên có:

- Mục tiêu và tiêu chí nghiệp vụ liên quan.
- Sản phẩm, edition, release và môi trường áp dụng.
- Hoạt động cấu hình, đối tượng, khóa và phạm vi.
- Giá trị trước/sau cùng ý nghĩa.
- Dữ liệu chủ và các phụ thuộc cần có.
- Cách triển khai hoặc chuyển thay đổi theo mô hình.
- Ca kiểm thử và vùng hồi quy dự kiến.
- Giới hạn, giả định và nội dung chưa hoàn tất.

Không cần chép mọi bước màn hình vào nhiều nơi. Nếu tài liệu gốc đã mô tả quy trình, ca kiểm thử có thể tham chiếu rồi bổ sung dữ liệu và điểm xác nhận riêng.

### 5.2. Dùng phiên bản cụ thể, không chỉ chữ “mới nhất”

Ghi phiên bản hoặc mốc trạng thái được kiểm thử. Một liên kết tới tài liệu luôn cập nhật có thể phục vụ tra cứu hiện tại, nhưng chưa đủ làm bằng chứng cho lần chạy lịch sử nếu nội dung đã thay đổi.

Ví dụ:

```text
CFG-017 v1.0 — thiết kế dùng trong RUN-01
CFG-017 v1.1 — có sửa liên quan DEF-017-01, dùng trong RUN-02/RUN-03
```

Tên phiên bản chỉ có nghĩa khi tương ứng nội dung và trạng thái thật. Không đổi tên v1.0 thành v1.1 mà không ghi phần thay đổi.

### 5.3. Tài liệu và trạng thái triển khai là hai bằng chứng khác nhau

Tài liệu mô tả INV-B không chứng minh môi trường thử đã có INV-B. Cần tham chiếu cơ chế chuyển, phiên bản hoặc gói và đọc giá trị thực tế tại môi trường kiểm thử khi cần.

Cũng không mặc định mã transport hoặc trạng thái nhập thành công chứng minh mọi dữ liệu phụ thuộc đã đúng. Khi chuẩn bị ca, ghi phần nào được chuyển, phần nào được duy trì riêng và phần nào được cung cấp như dữ liệu thử.

## 6. Tổ chức test case để tạo bằng chứng có ý nghĩa

### 6.1. Viết kết quả mong đợi trước khi chạy

Một ca cần có tiền điều kiện, dữ liệu và kết quả mong đợi độc lập với kết quả vừa quan sát. Nếu đợi hệ thống ghi nhận rồi chép lại làm “mong đợi”, ca không còn là phép đối chiếu.

Nên tách các điểm xác nhận:

| Lớp kiểm tra | Ví dụ |
|---|---|
| Dữ liệu đầu vào | Đúng vật tư, đối tác, đơn vị tổ chức và ngày |
| Chức năng | Thao tác được chấp nhận hoặc bị chặn theo quy tắc |
| Chứng từ | Đúng tham chiếu, số lượng và trạng thái |
| Giá trị | Đúng giá, tiền tệ, cơ sở và tổng |
| Kế toán/quản trị | Đúng tài khoản, company code, đối tượng chi phí hoặc profit center trong phạm vi |
| Luồng sau | Có đầu ra hoặc trạng thái tiếp theo đúng yêu cầu |

Không phải ca nào cũng cần mọi lớp, nhưng những lớp cần chứng minh phải có điểm xác nhận rõ ràng.

### 6.2. Chọn ca theo ảnh hưởng

Một ca thành công thường chưa đủ cho thay đổi quy tắc. Có thể cần ca ngoại lệ, ca biên, ca quyền hoặc ca hồi quy cho phạm vi khác cùng dùng thành phần.

Không tạo nhiều ca chỉ đổi tên nhưng kiểm cùng một hành vi. Cũng không dùng số lượng test case làm thước đo duy nhất của độ bao phủ. Mối liên hệ với tiêu chí và rủi ro mới giúp đánh giá.

## 7. Mỗi test run phải giữ đủ ngữ cảnh

| Thông tin | Nội dung cần ghi |
|---|---|
| ID và test case | Lần chạy này thực hiện kịch bản nào? |
| Phiên bản | Cấu hình, bản xây dựng hoặc gói nào đang được thử? |
| Môi trường | Hệ thống, client/tenant, edition/release liên quan |
| Người và thời điểm | Ai thực hiện; ngày, giờ và múi giờ khi cần |
| Dữ liệu | Mã đối tượng, phạm vi tổ chức và trạng thái đầu |
| Kết quả từng điểm | Mong đợi và thực tế, gồm giá trị hoặc trạng thái cụ thể |
| Chứng từ | Khóa đủ để tra cứu các đối tượng tạo hoặc sử dụng |
| Bằng chứng | ID hoặc liên kết tới ảnh, tệp, log và đối chiếu |
| Defect | Sai lệch nào đã mở và tình trạng xử lý? |
| Kết thúc dữ liệu | Giữ lại, đảo, reset hoặc còn mở theo quy ước |

Trong SAP Cloud ALM, một test case có thể có nhiều test run và lịch sử kết quả của từng lần. Công cụ cũng liên kết kết quả với defect trong phạm vi hỗ trợ. [SAP Help — Test Execution Concepts](https://help.sap.com/docs/cloud-alm/applicationhelp/test-execution-concepts).

Các trạng thái trong công cụ có định nghĩa riêng. Nếu dự án dùng nhãn tổng hợp khác, cần mô tả quy tắc quy đổi, không tùy ý dùng “passed” cho một ca chưa thực hiện.

## 8. Quản lý bằng chứng: đủ để kiểm tra, không phải càng nhiều càng tốt

### 8.1. Bốn thuộc tính của bằng chứng hữu ích

- **Đúng nguồn:** xuất phát từ lần chạy và hệ thống đang được báo cáo.
- **Đủ ngữ cảnh:** có đối tượng, khóa, phạm vi, ngày hoặc bộ lọc cần thiết.
- **Gắn tiêu chí:** người đọc biết bằng chứng hỗ trợ điểm xác nhận nào.
- **Tra lại được:** có vị trí ổn định và người tiếp nhận mở được theo quyền.

Một ảnh đẹp nhưng chỉ có dấu xanh không chứng minh lượng, tài khoản hoặc đối tượng đúng. Một tệp log dài cũng không hữu ích nếu không chỉ rõ sự kiện và dòng liên quan.

### 8.2. Các loại bằng chứng bổ sung cho nhau

| Loại | Chứng minh tốt điều gì? | Giới hạn cần ghi |
|---|---|---|
| Ảnh màn hình | Dữ liệu và trạng thái tại thời điểm quan sát | Có thể thiếu phần bị cuộn hoặc bộ lọc |
| Tệp xuất | Nhiều dòng, số lượng và phép đối chiếu | Cần giữ điều kiện chọn và thời điểm |
| Log | Trình tự xử lý, mã lỗi, tham chiếu kỹ thuật | Không tự chứng minh ý nghĩa kế toán đúng |
| Chứng từ SAP | Dữ liệu giao dịch và liên kết ứng dụng | Cần đủ khóa, quyền và môi trường để mở |
| Bảng tính đối chiếu | Tính toán và giải thích chênh lệch | Không thay chứng từ hoặc trạng thái thật trong SAP |
| Trạng thái triển khai | Thành phần đã được chuyển hoặc kích hoạt theo công cụ | Cần kiểm tra phụ thuộc và hành vi thực tế |

### 8.3. Giữ bản gốc và ghi chú có phân biệt

Có thể thêm mũi tên hoặc ghi chú vào bản trình bày, nhưng cần giữ khả năng nhận diện đâu là dữ liệu gốc, đâu là giải thích. Không sửa số hoặc cắt mất phần làm thay đổi ý nghĩa rồi dùng làm bằng chứng đạt.

Nếu xuất lại sau sửa, lưu thành bằng chứng mới, gắn đúng run. Không thay tệp lỗi cũ bằng tệp mới đạt trong cùng liên kết mà không lưu lịch sử.

### 8.4. Tên và chỉ mục bằng chứng

Một quy ước minh họa:

```text
CHG017_TC01_RUN01_EV01_input
CHG017_TC01_RUN01_EV02_material_document
CHG017_TC01_RUN01_EV03_accounting
CHG017_TC01_RUN02_EV01_retest_input
```

Không nhất thiết đưa mọi thông tin vào tên tệp. Một chỉ mục tốt có thể lưu ID, loại, môi trường, run, chứng từ, điểm xác nhận và vị trí. Nhờ đó, đổi tên hiển thị không làm mất quan hệ.

## 9. Tình huống học tập: cấu hình tài khoản tồn kho và bằng chứng MM/FI

### 9.1. Mục tiêu và dữ kiện

Yêu cầu giả định **REQ-017**: một phạm vi vật tư thử sử dụng tài khoản tồn kho mới theo thiết kế đã được tài chính xác nhận. Thay đổi **CHG-017** được mô tả trong tài liệu **CFG-017**.

Trong tình huống:

- Company code C100, plant P100, tiền tệ VND.
- Phạm vi định giá và các khóa xác định tài khoản đã được dự án chốt.
- Vật tư thử MAT-T thuộc valuation class 3100 trong ngữ cảnh được giao.
- Tài khoản tồn cũ được gọi là INV-A; tài khoản mong muốn là INV-B.
- INV-A và INV-B chỉ là nhãn tài khoản trong bài, không phải mã sổ cái SAP có thể nhập trực tiếp.
- Một valuation class khác, 3200, vẫn cần dùng tài khoản INV-C theo dữ kiện hồi quy.
- Nhận hàng theo đơn mua 100 đơn vị, giá 40.000 VND/đơn vị; giá định giá tương ứng, không chênh lệch, không thuế hoặc phí; chưa có hóa đơn supplier.
- Dùng môi trường thử và các bộ dữ liệu riêng cho từng lần chạy.

SAP mô tả xác định tài khoản vật tư phụ thuộc nhiều yếu tố như chart of accounts, sự kiện nghiệp vụ, valuation area/grouping và valuation class theo quy tắc. Vì vậy, tài liệu cấu hình cần ghi đủ khóa, không chỉ tài khoản đích. [SAP Learning — Account Determination Factors](https://learning.sap.com/courses/configuring-supply-chain-business-scenarios-in-sap-s4hana-cloud-public-edition/setting-up-account-determination_c2813e02-88a0-422f-af4a-28bc70b3179b).

### 9.2. Tiêu chí chấp nhận của ca chính

```text
Giá trị nhận = 100 × 40.000 = 4.000.000 VND
Tồn vật tư tăng = 100 đơn vị
Nợ tài khoản tồn kho INV-B = 4.000.000 VND
Có tài khoản trung gian nhận hàng/hóa đơn = 4.000.000 VND
```

Các tên tài khoản mô tả theo thiết kế của bài. Với ca nhận có định giá theo đơn mua không gán đối tượng tiêu dùng này, cần đọc chứng từ vật tư và kế toán tương ứng; tài liệu SAP phân biệt khóa BSX cho ghi nhận tồn và WRX cho GR/IR trong mô hình. [SAP Learning — Account Determination for Specific Transactions](https://learning.sap.com/courses/cross-functional-customizing-in-sap-s-4hana-materials-management/setting-up-account-determination-for-specific-transactions).

Đúng 4.000.000 VND nhưng vào INV-A vẫn là không đạt tiêu chí. Cân Nợ/Có không thay cho kiểm tra đúng tài khoản.

### 9.3. Bộ hồ sơ cần liên kết

| ID | Nội dung |
|---|---|
| REQ-017 | Quy tắc tài khoản cho phạm vi 3100 và giới hạn ảnh hưởng |
| CFG-017 v1.0 | Khóa, giá trị và phụ thuộc của phương án đầu |
| TC-017-01 | Nhận 100 đơn vị và kiểm tra INV-B/GR-IR |
| TC-017-02 | Hồi quy class 3200 vẫn dùng INV-C |
| RUN-01 | Lần thực thi đầu của TC-017-01 tại môi trường thử |
| DEF-017-01 | Sai tài khoản quan sát trong RUN-01 |
| CFG-017 v1.1 | Nội dung sửa và phiên bản được kiểm tra lại |
| RUN-02 | Kiểm tra lại TC-017-01 với bộ dữ liệu riêng |
| RUN-03 | Hồi quy TC-017-02 |

Các mã là mô hình tài liệu, không phải kết quả tác giả đã chạy trên một hệ thống thật.

## 10. Quản lý lần chạy lỗi và kiểm tra lại

### 10.1. RUN-01: cùng số tiền nhưng sai tài khoản

Giả sử RUN-01 ghi nhận đủ 100 đơn vị và tạo chứng từ kế toán 4.000.000 VND, nhưng dòng tồn vào INV-A. Kết quả phải giữ là **không đạt** tại điểm kiểm tra tài khoản.

Bằng chứng cần gồm:

- Bộ dữ liệu và trạng thái đầu riêng của RUN-01.
- Chứng từ nhận đúng 100 đơn vị.
- Dòng kế toán thật tại INV-A, cùng tiền tệ và phạm vi.
- Phiên bản CFG-017 v1.0 và trạng thái cấu hình tại môi trường thử.
- DEF-017-01 với kết quả mong đợi INV-B và kết quả thực tế INV-A.

Không đánh PASS chỉ vì nhận hàng thành công. Không sửa ảnh hoặc đổi cột “mong đợi” thành INV-A để làm hồ sơ khớp.

### 10.2. Chẩn đoán và sửa

Trong tình huống, sau điều tra xác nhận dòng xác định tài khoản áp dụng tại môi trường thử chưa đúng phương án. Nhóm ghi rõ nguyên nhân đã xác nhận và sửa trong CFG-017 v1.1, cùng tham chiếu triển khai tương ứng.

Nếu nguyên nhân còn là giả thuyết, phải ghi chưa xác nhận. Không tự quy lỗi cho cấu hình chỉ từ việc một dòng vào tài khoản khác; cần kiểm tra vật tư, class, khóa, môi trường và dữ liệu giao dịch.

### 10.3. RUN-02: bộ dữ liệu độc lập

RUN-02 dùng một đơn mua thử và chứng từ nhận riêng, cùng điều kiện kinh tế để so sánh. Không nhận thêm 100 trên cùng nghĩa vụ rồi coi đó là cùng tình huống ban đầu.

Nếu cần reset hoặc đảo dữ liệu RUN-01, thực hiện theo quy ước môi trường và giữ tham chiếu xử lý. Việc sửa cấu hình không tự đảo 4.000.000 đã ghi vào INV-A trong RUN-01.

Kết quả kiểm tra lại giả định:

| Điểm xác nhận | Mong đợi | Thực tế RUN-02 | Kết luận |
|---|---|---|---|
| Lượng nhận | 100 | 100 | Đạt |
| Giá trị | 4.000.000 VND | 4.000.000 VND | Đạt |
| Tài khoản tồn | INV-B | INV-B | Đạt |
| Đối ứng | GR/IR phù hợp | Đúng theo dữ kiện | Đạt |
| Tham chiếu | Đúng đơn và dòng RUN-02 | Đã kiểm chứng trong tình huống | Đạt |

Phải giữ liên kết DEF-017-01 → bản sửa → RUN-02. Trạng thái lỗi có thể được xử lý theo quy trình dự án, nhưng không đổi lịch sử RUN-01 thành một lần đạt.

### 10.4. RUN-03: chứng minh giới hạn ảnh hưởng

Dùng vật tư thử thuộc class 3200 đã được chuẩn bị, kiểm tra tài khoản INV-C vẫn được chọn. Ca hồi quy này xác nhận một vùng ảnh hưởng đã nêu; không chứng minh mọi class, plant hoặc nghiệp vụ khác trong hệ thống đều không bị ảnh hưởng.

Kết luận bàn giao cần giới hạn đúng phạm vi đã chạy.

## 11. Quản lý trạng thái mà không làm mất lịch sử

### 11.1. Các trạng thái có ý nghĩa khác nhau

| Nội dung | Trạng thái có thể dùng trong quy ước dự án |
|---|---|
| Tài liệu | Đang soạn, đã rà soát, đã thống nhất, bị thay thế |
| Cấu hình | Chưa thực hiện, đã lưu tại nguồn, đã chuyển, đã xác minh tại đích |
| Test case | Đang chuẩn bị, sẵn sàng thực thi, cần cập nhật |
| Test run | Chưa chạy, đang chạy, đạt, không đạt, bị chặn hoặc hủy theo định nghĩa công cụ |
| Defect | Mới ghi nhận, đang xử lý, chờ kiểm tra lại, đã xác nhận xử lý |
| Bàn giao | Chưa đủ điều kiện, đủ phạm vi được xác nhận, còn giới hạn được ghi |

Đây là các nhãn minh họa; phải dùng định nghĩa của công cụ và dự án. “Đã chuyển” không đồng nghĩa “đã kiểm thử đạt”; “đã sửa lỗi” chưa đồng nghĩa có bằng chứng kiểm tra lại.

### 11.2. Sửa test case sau khi đã có kết quả

Có thể phát hiện test case thiếu bước hoặc mong đợi sai. Khi đó, ghi lý do cập nhật, phiên bản mới và đánh giá những lần chạy nào không còn đủ để hỗ trợ kết luận hiện tại.

Không xóa một kết quả lỗi chỉ vì sau đó nhận ra ca chưa đúng. Ghi rõ kết quả là vấn đề của ứng dụng, dữ liệu thử hay thiết kế ca, rồi liên kết phiên bản sửa và lần chạy mới.

Trong SAP Cloud ALM, một số thay đổi trạng thái ca có ảnh hưởng cách kết quả xuất hiện trong ứng dụng thực thi hoặc báo cáo. Cần kiểm tra tài liệu và giữ lịch sử phù hợp, không đổi trạng thái chỉ để làm báo cáo đẹp hơn.

### 11.3. Theo dõi cả hiện tại và lịch sử

Báo cáo hiện tại có thể lấy kết quả mới nhất đủ điều kiện theo quy tắc dự án. Lịch sử vẫn cần cho biết đã có lỗi gì, được sửa ra sao và bản nào được chấp nhận.

SAP Cloud ALM cung cấp danh sách các test run và lịch sử hành động, kết quả, defect để truy lại quá trình. [SAP Help — Tracking Test Results](https://help.sap.com/docs/cloud-alm/applicationhelp/tracking-test-results).

## 12. Chọn bằng chứng cho thay đổi khác loại

| Loại thay đổi | Bằng chứng cấu hình | Bằng chứng nghiệp vụ |
|---|---|---|
| Giá hoặc dung sai | Khóa, giá trị, phạm vi và điều kiện | Ca trong/ngoài ngưỡng, cơ sở tính và trạng thái |
| Dữ liệu tổ chức | Mã và các quan hệ gán | Giao dịch đúng tổ hợp; ca không hợp lệ được kiểm soát |
| Phân bổ CO | Đối tượng, giá, đơn vị và quan hệ | Lượng, giá trị gửi/nhận, tài khoản và tổng ròng |
| Quyền | Vai trò và phạm vi theo thiết kế | Người có quyền thực hiện được; người không có quyền bị ngăn |
| Tích hợp | Phiên bản, ánh xạ và cơ chế xử lý | Khóa sự kiện, trạng thái hai phía, chứng từ, lỗi và gửi lại |
| Thanh toán | Thiết lập và dữ liệu phụ thuộc | Đề xuất/đầu ra thử, tài khoản được chọn và trạng thái phù hợp |

Không dùng một bộ ảnh cấu hình làm bằng chứng chung cho mọi loại thay đổi. Bằng chứng cần phù hợp rủi ro và tiêu chí của đối tượng.

## 13. Phân công quản lý nội dung và kiểm chứng

| Vai trò | Trách nhiệm tiêu biểu |
|---|---|
| Functional phụ trách | Giữ nội dung cấu hình, liên kết yêu cầu và xác định tác động nghiệp vụ |
| Người thiết kế test | Xây dữ liệu, bước và mong đợi có thể kiểm tra |
| Người thực thi | Ghi kết quả thật, chứng từ, thời điểm và bằng chứng của từng run |
| Người xử lý lỗi | Cập nhật nguyên nhân, bản sửa và phạm vi cần kiểm tra lại |
| Quản lý kiểm thử | Theo dõi bao phủ, trạng thái, bằng chứng và phần chưa thực thi |
| Chủ quy trình/key user được giao | Xác nhận tính phù hợp nghiệp vụ trong thẩm quyền |
| Nhóm vận hành hoặc tiếp nhận | Kiểm tra khả năng truy cập, tra cứu và sử dụng hồ sơ bàn giao |

Một người có thể đảm nhiệm nhiều vai trò theo tổ chức, nhưng trách nhiệm cần được ghi rõ. Người chỉnh cấu hình không tự thay chủ nghiệp vụ quyết định chấp nhận một giới hạn ngoài thẩm quyền.

Đơn vị giữ kho tài liệu cần có cách quản lý truy cập, phiên bản và thời gian lưu theo quy ước dự án. Không tự đặt một thời hạn lưu cố định cho mọi loại bằng chứng hoặc mọi tổ chức.

## 14. Mẫu chỉ mục bàn giao

```text
Mã thay đổi và phạm vi:
Yêu cầu/tiêu chí được đáp ứng:
Tài liệu cấu hình cùng phiên bản được chấp nhận:
Môi trường, edition/release và mốc triển khai:
Gói/phiên bản triển khai cùng phụ thuộc:
Danh sách test case và phiên bản:
Các test run có hiệu lực cho kết luận hiện tại:
Bằng chứng và chứng từ trọng yếu:
Defect đã xử lý cùng lần kiểm tra lại:
Defect hoặc giới hạn còn mở:
Phạm vi chưa kiểm thử và lý do:
Trạng thái dữ liệu sau các phép thử:
Người xác nhận và ngày xác nhận:
Nơi quản lý chính và quyền truy cập của bên nhận:
```

Chỉ mục trỏ đến nội dung chi tiết, không cần chép toàn bộ log hoặc ảnh vào phần bàn giao. Một người tiếp nhận nên tìm được câu trả lời từ yêu cầu tới chứng từ mà không phải hỏi người thực hiện nhớ số nào.

## 15. Bài tập tự kiểm tra

### Đề bài

Dùng tình huống CHG-017. Một nhóm nộp:

- CFG-017 mang nhãn “final” nhưng không có phiên bản hoặc môi trường.
- Một ảnh nhận 100 đơn vị và thông báo thành công.
- Tổng giá trị 4.000.000 VND.
- RUN-01 được đánh PASS dù dòng kế toán vào INV-A.
- Sau sửa, ảnh cũ được thay bằng ảnh mới vào INV-B; không còn liên kết DEF-017-01.
- Không kiểm tra class 3200.

Hãy xác định các vấn đề, đề xuất bộ hồ sơ cần bổ sung và viết kết luận phù hợp khi RUN-02 đã đạt nhưng ca hồi quy chưa chạy.

### Gợi ý tự đối chiếu

**Phiên bản:** Cần khóa cấu hình, edition/release, môi trường, phiên bản được thực thi và tham chiếu triển khai. Chữ “final” không đủ để biết nội dung nào đã được kiểm.

**Bằng chứng:** Cần chứng từ vật tư và kế toán với khóa, phạm vi, lượng, giá trị và tài khoản. Thông báo thành công và tổng tiền không chứng minh INV-B đã được dùng.

**RUN-01:** Phải giữ không đạt tại tiêu chí tài khoản. Không đổi mong đợi hoặc thay lịch sử bằng kết quả sau sửa. Giữ DEF-017-01, bản sửa CFG-017 v1.1 và RUN-02 riêng.

**Hồi quy:** TC-017-02 kiểm tra class 3200 vẫn INV-C là phạm vi đã xác định, cần chạy hoặc ghi rõ chưa có bằng chứng. Không tự suy đạt từ ca 3100.

**Kết luận phù hợp:** Ca chính tại môi trường và phiên bản đã nêu đạt sau sửa theo RUN-02; RUN-01 được giữ làm lịch sử lỗi. Ca hồi quy class 3200 chưa thực hiện, nên kết luận hiện tại chưa bao phủ phần đó. Trạng thái bàn giao theo tiêu chí dự án phải phản ánh giới hạn này.

## 16. Tiêu chí hoàn thành

Bộ hồ sơ đạt mục tiêu khi xác định được phiên bản cấu hình, các tiêu chí đã kiểm, từng lần chạy và chứng từ hỗ trợ; lỗi cùng kết quả kiểm tra lại được giữ liên kết; phần chưa kiểm hoặc chưa đủ điều kiện được ghi rõ.

Tài liệu cấu hình và bằng chứng kiểm thử khi được quản lý cùng ngữ cảnh giúp functional bàn giao một giải pháp có thể kiểm tra, đồng thời hỗ trợ vận hành truy lại nguyên nhân khi giao dịch thực tế cho kết quả khác dự kiến.
