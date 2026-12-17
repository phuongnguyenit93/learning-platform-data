# Phân biệt unit test cấu hình, integration test, regression test và UAT

> **Chương:** Kiểm thử nghiệp vụ  
> **Phạm vi:** SAP_FUNCTIONAL — cấu hình và kiểm chứng quy trình nghiệp vụ SAP về tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics; đối chiếu dữ liệu chủ, chứng từ và bút toán giữa các phân hệ để tìm sai lệch.

## 1. Mục tiêu và bối cảnh

Sau bài này, người học có thể:

1. Giải thích **unit test cấu hình**, **integration test**, **regression test** và **User Acceptance Testing (UAT)** khác nhau về **mục tiêu, phạm vi, người chịu trách nhiệm, loại bằng chứng và tiêu chí kết thúc**.
2. Chọn lớp kiểm thử phù hợp khi thay đổi một quy tắc SAP, khi ghép các phân hệ thành quy trình đầu cuối, khi chuyển transport hoặc khi người dùng nghiệp vụ xác nhận sẵn sàng vận hành.
3. Viết test case có **điều kiện đầu vào, bước thực hiện, kết quả mong đợi và điểm đối chiếu chứng từ/bút toán**, bao gồm cả tình huống lỗi và phân quyền.
4. Phân biệt **retest (kiểm lại lỗi vừa sửa)** với **regression test (kiểm các hành vi liên quan có thể bị ảnh hưởng)**.
5. Tổng hợp kết quả kiểm thử thành bằng chứng có thể truy vết từ **business requirement → cấu hình/quy trình → test → defect → quyết định nghiệm thu**.

Một giải pháp SAP Functional có thể vượt qua kiểm tra từng cấu hình nhưng vẫn thất bại khi đi từ mua hàng sang kho và FI; cũng có thể chạy đúng toàn bộ luồng kỹ thuật nhưng người dùng thực tế không chấp nhận vì thiếu phân quyền, báo cáo hoặc quy tắc phê duyệt. Bốn nhóm kiểm thử giải quyết **các câu hỏi khác nhau**; một trường hợp kiểm thử có thể tái sử dụng dữ liệu và thao tác, nhưng **không tự động thay thế** cho bằng chứng của nhóm kiểm thử khác.

Ví dụ trong bài sử dụng mã company code, plant, material và số tiền **giả định để học**. Các t-code, ứng dụng và bút toán là ví dụ tham chiếu; phải đối chiếu cấu hình, phiên bản SAP ECC/SAP S/4HANA, quyền và chính sách kế toán trong hệ thống triển khai.

## 2. So sánh bốn nhóm kiểm thử

| Khía cạnh | Unit test cấu hình | Integration test | Regression test | UAT |
|---|---|---|---|---|
| **Câu hỏi chính** | Một quy tắc hoặc khối cấu hình hoạt động đúng chưa? | Các phân hệ, ứng dụng và bước nghiệp vụ liên kết có chạy đúng từ đầu đến cuối không? | Thay đổi mới có làm hỏng hành vi trước đây đang đúng không? | Người dùng nghiệp vụ có chấp nhận giải pháp đáp ứng công việc thực tế không? |
| **Đơn vị kiểm** | Một quy tắc determination, validation, pricing, tax, movement hoặc tập chức năng hẹp | Luồng tài liệu xuyên MM, SD, PP, FI/CO, kho, tích hợp hoặc nhiều pháp nhân | Bộ test đã được chọn theo vùng tác động và rủi ro, từ một quy tắc đến luồng đầu cuối | Kịch bản nghiệp vụ thực tế, ngoại lệ, vai trò, kiểm soát và kết quả vận hành |
| **Thời điểm thường gặp** | Sau khi cấu hình hoặc chỉnh một điểm chức năng | Khi các phần liên quan đã sẵn sàng để kết nối, thường ở giai đoạn SIT | Sau thay đổi cấu hình, code, mapping, dữ liệu hoặc nâng cấp; có thể chạy ở nhiều giai đoạn | Trước quyết định chấp nhận nghiệp vụ, thường sau khi luồng chính đủ ổn định |
| **Người thực hiện chính** | SAP Functional consultant; kết hợp developer khi có enhancement | SAP Functional ở các phân hệ, tester tích hợp, chủ interface và nghiệp vụ hỗ trợ | QA/test team, SAP Functional và automation team theo phạm vi | **Key user/process owner** thực thi và xác nhận; SAP Functional hỗ trợ |
| **Bằng chứng mạnh nhất** | Input → rule/config → output thực tế của phần được kiểm | Document flow, trạng thái, dữ liệu và bút toán đối chiếu xuyên phân hệ | So với hành vi kỳ vọng trước/sau thay đổi trên tập test liên quan | Business acceptance, vận hành đúng vai trò, xử lý ngoại lệ, chữ ký/phê duyệt theo quy trình |
| **Tiêu chí hoàn thành** | Quy tắc cục bộ khớp đặc tả, lỗi được xử lý | Luồng đầu cuối và đối soát đạt, interface/exception theo thiết kế | Không có lỗi hồi quy chưa được chấp nhận trong phạm vi rủi ro | Process owner xác nhận tiêu chí nghiệp vụ, defect còn mở và điều kiện go-live |

**Cần nhớ:** các loại test phân biệt theo **mục đích đánh giá**, không chỉ theo số màn hình hoặc số bước. Một script tạo PO rồi GR có thể là kiểm tra cấu hình hẹp, test tích hợp một phần hoặc regression case tùy yêu cầu, đối tượng và bằng chứng nó được dùng để đánh giá.

### 2.1. Unit test cấu hình không đồng nghĩa ABAP Unit

Trong dự án SAP Functional, “unit test” thường được dùng để chỉ **kiểm thử một đơn vị cấu hình/logic nghiệp vụ độc lập tương đối**, chẳng hạn:

- Với loại material và valuation class xác định, hệ thống chọn đúng G/L theo account determination.
- Với sales organization, customer, material và điều kiện giá xác định, pricing procedure trả đúng condition type/giá.
- Một tolerance group hoặc validation rule chặn chứng từ vượt ngưỡng và cho phép chứng từ hợp lệ.
- Một loại inspection type/QM rule tạo hoặc đánh giá dữ liệu theo điều kiện đã thiết lập.

Các thử nghiệm này có thể phải tạo một giao dịch ngắn để kích hoạt cấu hình. Do đó “unit” ở đây là **phạm vi logic được kiểm**, không nhất thiết là một hàm chạy độc lập với mọi hệ thống.

**ABAP Unit** là cơ chế kiểm thử tự động cấp mã nguồn cho đơn vị chương trình ABAP, thường do developer thiết kế với assertion và test double. Nó có thể hỗ trợ chất lượng của enhancement nhưng **không thay thế** việc kiểm chứng customizing từ góc nhìn SAP Functional. Một enhancement có thể có ABAP Unit PASS nhưng vẫn map sai FI account hoặc hoạt động sai với dữ liệu plant thật.

### 2.2. Integration test và System Integration Testing (SIT)

Integration test kiểm tra các **điểm nối**: giữa MM và FI, SD và FI, PP và kho, SAP và hệ thống ngoài, hoặc hai company code. Trong dự án, **SIT** thường chỉ giai đoạn/system test có phạm vi kiểm tra nhiều luồng đầu cuối. Tùy phương pháp triển khai, tên giai đoạn và mức độ kiểm thử có thể khác nhau.

Integration test phải quan sát được ít nhất:

1. **Thứ tự sự kiện**: chứng từ nào sinh trước, sau và ở kỳ nào.
2. **Liên kết**: document reference/document flow, số lượng, material, plant, partner, company code.
3. **Giao tiếp**: message/interface status, mapping, retry và xử lý lỗi nếu có.
4. **Hạch toán**: tài liệu FI/CO thực sự được ghi và khớp giá trị với nghiệp vụ theo cấu hình.
5. **Xử lý ngoại lệ**: lỗi một bước có bị phát hiện, thông báo cho đúng vai trò và có thể phục hồi an toàn hay không.

Tạo ra đủ số chứng từ không tự chứng minh luồng tích hợp đúng; cần đối chiếu **ngữ nghĩa dữ liệu và bút toán**.

### 2.3. Regression là mục tiêu kiểm sau thay đổi

Regression test trả lời: “**Điều gì trước đây hoạt động đúng, nay có còn đúng sau thay đổi này không?**”

Nó có thể bao gồm các unit case và integration case đã từng PASS, được chọn lại theo **phân tích tác động**. Ví dụ sửa account determination cho một valuation class thì chạy lại trường hợp GR liên quan, đồng thời chọn các trường hợp mua hàng, return, stock transfer hoặc phân loại vật tư dùng chung rule nếu có rủi ro ảnh hưởng.

Regression không phải lúc nào cũng cần chạy toàn bộ kho test. Cần **phân loại rủi ro**, ghi phiên bản baseline và giải thích vì sao chọn/bỏ từng vùng. Một bộ test tự động chạy lại mà không kiểm số FI document, inventory hoặc tax có thể tạo **PASS giả**.

**Retest** chỉ xác minh lỗi cụ thể đã được sửa, thường dùng chính input từng gây lỗi. **Regression** kiểm các hành vi khác có thể bị ảnh hưởng bởi thay đổi đó. Có trường hợp cần cả hai; không xem retest PASS là bằng chứng toàn bộ regression PASS.

### 2.4. UAT là chấp nhận nghiệp vụ

UAT do **business users/key users/process owners** chủ trì để xác nhận chức năng phục vụ đúng quy trình thực tế, vai trò, ngoại lệ và tiêu chí kinh doanh. SAP Functional chuẩn bị dữ liệu, hỗ trợ thực hiện, triage defect, giải thích cấu hình và đối chiếu kết quả, nhưng **không nên tự ký thay quyết định nghiệp vụ** nếu tổ chức yêu cầu process owner chấp thuận.

Ví dụ, trong quy trình mua hàng:

- Nhân viên mua có thể tạo đơn theo mức phê duyệt thực tế?
- Thủ kho có thể nhận từng phần đúng batch/serial, và hệ thống cảnh báo khi số lượng sai?
- Kế toán AP có thể đối chiếu PO–GR–invoice, nhận diện invoice bị block và xử lý theo quyền?
- Chủ quy trình có nhận được báo cáo tồn/GR/IR và bằng chứng kiểm soát đủ để chấp nhận vận hành?

Nếu giao dịch kỹ thuật đều tạo được nhưng nhân viên không đủ quyền hoặc quy trình xử lý thiếu hàng không phù hợp, UAT vẫn có thể **FAIL**.

## 3. Mối quan hệ giữa các nhóm kiểm thử

~~~mermaid
flowchart TD
    A[Business requirement và quy tắc SAP] --> B[Configuration unit tests]
    B --> C[Integration / SIT theo luồng đầu cuối]
    C --> D[UAT do key users và process owner xác nhận]
    B --> E[Baseline test cases]
    C --> E
    D --> E
    F[Transport, fix, enhancement hoặc upgrade] --> G[Phân tích tác động]
    G --> H[Retest lỗi liên quan]
    G --> I[Regression chọn theo rủi ro từ baseline]
    H --> J[Đối chiếu kết quả và evidence]
    I --> J
    J --> K{Đạt entry/exit criteria?}
    K -- Chưa --> L[Sửa defect hoặc xử lý ngoại lệ có phê duyệt]
    L --> F
    K -- Đạt --> M[Tiếp tục release hoặc nghiệm thu theo quyền]
~~~

Sơ đồ thể hiện **luồng logic thường gặp**, không phải chuỗi cứng bắt buộc cho mọi dự án. Unit test có thể chạy song song trong lúc viết integration case; regression diễn ra nhiều lần sau các thay đổi; UAT có thể bổ sung vòng thử khi người dùng phát hiện khoảng trống. Các nhãn như SIT, UAT, smoke test hay dress rehearsal thuộc cách quản lý dự án và cần được quy định rõ trong test strategy.

**Smoke test** là tập kiểm ngắn xác nhận môi trường/build đủ hoạt động để tiếp tục. Nó hỗ trợ phát hiện sớm lỗi cấu hình môi trường, nhưng không mặc nhiên thay thế unit, integration, regression hoặc UAT.

## 4. Chuẩn bị test case SAP Functional

### 4.1. Các chiều dữ liệu phải khóa

| Nhóm | Dữ liệu tối thiểu | Nguy cơ nếu thiếu |
|---|---|---|
| **Môi trường** | System/client, landscape (DEV/QA/UAT), phiên bản build, transport/release đã nhập | Kết quả PASS ở cấu hình cũ bị dùng cho build mới |
| **Tổ chức** | Company code, plant, storage location, purchasing/sales organization, controlling area khi áp dụng | Quy tắc chọn sai account, tax, pricing hoặc số dư |
| **Dữ liệu chủ** | Material/BP, valuation class, UoM, G/L, tax code, cost center, BOM/routing nếu cần | Script chạy nhưng kiểm sai dữ kiện gốc |
| **Giao dịch nguồn** | PO/SO/production order, lượng/giá, ngày, partner, batch, serial | Không thể tái hiện hoặc đối chiếu downstream |
| **Thời gian** | Fiscal year/period, posting date, exchange rate date, lịch giao/nhận, cut-off | Chứng từ đúng logic nhưng post nhầm kỳ |
| **Quyền** | Business role, permission, workflow level, người duyệt | Test bằng superuser PASS nhưng UAT người dùng thật FAIL |
| **Đầu ra** | Material document, delivery, billing, accounting document, CO object, report/interface message | Không kiểm được đối chiếu liên phân hệ |
| **Trạng thái** | Open/posted/reversed/blocked/partially processed, test data reset policy | Chạy lại gây trùng chứng từ hoặc hiểu sai số dư |

**Mỗi test phải có ít nhất:** ID duy nhất, mục tiêu, requirement ID, điều kiện tiên quyết, dữ liệu test, bước kiểm, kết quả mong đợi có thể đo, actual result, bằng chứng, trạng thái, người thực hiện, môi trường/build và thời điểm.

Test tốt tránh câu kỳ vọng mơ hồ như “hệ thống hoạt động đúng”. Thay bằng “GR 50 chiếc tạo material document; theo giả định định giá, FI ghi Nợ tồn kho 10.000.000 VND/Có GR/IR 10.000.000 VND ở company code C100, kỳ 11/2026, có PO history liên kết”.

### 4.2. Truy vết từ yêu cầu đến chứng từ

Một mẫu quan hệ:

~~~text
Requirement R-P2P-01: Nhập vật tư theo PO phải ghi nhận đúng tồn và GR/IR.
    |
    +-- Config rule: valuation class + movement/account determination
    |      +-- UT-MM-FI-01: GR định giá cho material/plant đã chọn
    |
    +-- E2E scenario: PO -> GR -> Invoice -> FI
    |      +-- IT-P2P-01: 50 chiếc, 200.000 VND/chiếc
    |      +-- IT-P2P-02: Nhận thiếu và invoice vượt GR
    |
    +-- Change impact: thay quy tắc account determination
    |      +-- RT-P2P-01: chạy lại IT-P2P-01
    |      +-- RT-MM-02: các movement liên quan có thể bị ảnh hưởng
    |
    +-- Business acceptance:
           +-- UAT-P2P-01: nhân viên mua, kho và AP xử lý đúng vai trò
~~~

Requirement–test traceability giúp biết một thay đổi đã được kiểm tới đâu, yêu cầu nào chưa có test và defect ảnh hưởng quy trình nào. Một ticket “fixed” chưa đủ để đưa vào release nếu không có **retest và regression evidence tương ứng**.

## 5. Tình huống xuyên suốt: quy trình mua hàng đến kế toán (P2P)

### 5.1. Dữ liệu giả định chung

Doanh nghiệp thực hiện kiểm thử trên hệ thống QA, với các giả định dưới đây nhằm tách lỗi logic khỏi thuế và định giá phức tạp:

| Tham số | Giá trị |
|---|---|
| Company code | **C100** |
| Plant / kho | **P100 / S001** |
| Purchasing organization | **PO100** |
| Material | **RM-500**, vật tư tồn kho có định giá |
| Vendor | **V-100**, dữ liệu nhà cung cấp đã hợp lệ |
| PO quantity | **50 chiếc** |
| Đơn giá mua | **200.000 VND/chiếc** |
| Thành tiền | **10.000.000 VND** trước thuế |
| Kỳ hạch toán | **11/2026**, giả định kỳ đang mở |
| Giá nhập kho | Bằng đơn giá PO; không có chênh lệch giá, phí, tỷ giá hoặc đánh giá bổ sung |
| Thuế | Bỏ qua trong bài số học, không suy ra thiết lập thuế của doanh nghiệp thật |
| Quy trình | PO → GR định giá → logistics invoice → FI; không có payment, return hoặc reversal |

Tại công ty thật, tài khoản và bút toán có thể phụ thuộc material type, price control, valuation area, OBYC/account determination và các điều kiện khác. Bảng kết quả sau đây là **bút toán dự kiến của ví dụ đơn giản**, không phải khẳng định mọi hệ thống dùng đúng một mẫu bút toán.

~~~text
PO 50 chiếc × 200.000 VND = 10.000.000 VND

Bước 1: PO được tạo và duyệt.
  Chưa tự phát sinh bút toán tồn/AP chỉ vì có PO.

Bước 2: GR định giá 50 chiếc.
  Nợ Hàng tồn kho   10.000.000 VND
  Có  GR/IR         10.000.000 VND

Bước 3: Logistics invoice 50 chiếc, không có chênh giá.
  Nợ GR/IR          10.000.000 VND
  Có  Phải trả NCC  10.000.000 VND

Sau bước 3 trong tình huống cơ sở:
  Tồn tăng:          50 chiếc, giá trị 10.000.000 VND
  GR/IR thuần:       0 VND
  AP từ invoice:     10.000.000 VND
~~~

Kiểm quantity **và** value: đúng 50 chiếc nhưng sai giá trị FI vẫn là lỗi; FI khớp số tiền nhưng GR vào sai plant hoặc stock type cũng là lỗi. Không lấy chứng từ PO làm bằng chứng GR đã post, hoặc lấy logistics invoice được tạo làm bằng chứng AP đã post nếu trạng thái còn parked/blocked trước hạch toán.

### 5.2. Unit test cấu hình: account determination của GR

**Mục tiêu UT-P2P-01:** với material **RM-500**, plant **P100** và GR hợp lệ theo PO, các điều kiện account determination tạo bút toán tồn kho/GR/IR đúng cấu hình đã phê duyệt.

**Tiền điều kiện:** material master, valuation class, G/L mapping, movement type, period và vendor/PO phù hợp; ghi transport và build đang kiểm. Kiểm riêng một giao dịch có lượng nhỏ nếu cần để cô lập quy tắc, sau đó đối chiếu document.

**Các bước:**

1. Xác nhận rule cấu hình áp cho plant/material/valuation class và điều kiện tài khoản đang hiệu lực.
2. Tạo dữ liệu nguồn đủ kích hoạt GR hoặc dùng test fixture đã được chuẩn bị.
3. Post GR trong QA theo quyền và kiểm material document.
4. Mở accounting document của GR (nếu giao dịch có định giá như giả định); kiểm tài khoản, debit/credit, amount, company code, posting period.
5. Thử dữ liệu âm phù hợp: vật tư/plant khác làm chọn account khác hoặc bị từ chối đúng quy tắc, không tùy tiện dùng tài khoản dự phòng.

**PASS khi:** rule trả đúng đầu ra và thông báo lỗi cho điều kiện kiểm. **Giới hạn:** UT không chứng minh invoice receipt hoặc quy trình phê duyệt end-to-end đã vận hành đúng; các nội dung đó thuộc integration/UAT.

### 5.3. Integration test: PO → GR → Invoice → FI

**Mục tiêu IT-P2P-01:** cả chuỗi nghiệp vụ chạy thông suốt và số lượng/giá trị được đối chiếu từ MM sang FI.

| Bước | Thao tác kiểm thử | Kết quả mong đợi/bằng chứng |
|---|---|---|
| **1. PO** | Tạo và duyệt PO RM-500, P100, 50 chiếc × 200.000 | PO có đúng company/plant/vendor/UoM, giá, trạng thái phê duyệt |
| **2. GR** | Nhập 50 chiếc tham chiếu PO | Material document 50 chiếc ở P100/S001; PO history cập nhật |
| **3. FI của GR** | Xem FI document liên kết GR | Theo giả định: tồn kho +10.000.000 và GR/IR +10.000.000 ở C100 |
| **4. Invoice** | Post logistics invoice theo 50 chiếc, cùng giá | Invoice document được post đúng; không bị lỗi tolerance trong kịch bản cơ sở |
| **5. FI của invoice** | Xem tài liệu AP/GR/IR | Nợ GR/IR 10.000.000, Có AP 10.000.000 theo giả định |
| **6. Đối chiếu** | Xem PO history, tồn, GR/IR, AP và document flow | Số lượng nhận = 50, GR/IR net = 0, AP = 10.000.000, không có duplicate |

**Tình huống lỗi IT-P2P-02 — Nhận thiếu:** giữ PO 50 nhưng GR chỉ **48 chiếc** (**9.600.000 VND**). Nếu nhà cung cấp gửi hóa đơn **50 chiếc = 10.000.000 VND**, lượng/giá trị invoice vượt GR tương ứng **2 chiếc = 400.000 VND**. Kết quả kỳ vọng phụ thuộc **cấu hình tolerance và invoice blocking**: hệ thống có thể cho phép post với chênh lệch, tạo payment block hoặc yêu cầu xử lý khác. Test phải kiểm **quy tắc thực tế đã phê duyệt**, không mặc định bất kỳ chênh lệch nào cũng tự động bị block.

**Tình huống lỗi IT-P2P-03 — Kỳ bị đóng:** GR có posting date thuộc kỳ không còn được phép post. Test cần xác nhận hệ thống chặn đúng quy tắc, trả lỗi rõ, **không tạo material/FI document nửa chừng**. Sau đó sử dụng dữ liệu/ngày hợp lệ trong môi trường QA để kiểm lại; không tự ý mở kỳ kế toán thật để làm đẹp kết quả test.

### 5.4. Regression test sau khi sửa cấu hình

Giả sử đội SAP Functional đổi account determination cho một valuation class mà **RM-500** sử dụng. Kiểm retest cho lỗi cụ thể và bộ regression theo phân tích tác động:

| Case | Cần giữ hành vi đúng nào? | Lý do vào regression |
|---|---|---|
| **RT-01** | GR RM-500 vẫn ghi đúng inventory và GR/IR | Đụng trực tiếp rule mới |
| **RT-02** | Invoice sau GR vẫn clearing đúng GR/IR và tạo AP | Đảm bảo downstream không bị ảnh hưởng |
| **RT-03** | GR của vật tư khác dùng cùng valuation/account determination vẫn đúng | Tránh sửa một vật tư gây sai loại vật tư khác |
| **RT-04** | Return/reversal của GR giữ đúng lượng và giá trị net | Phát hiện sai bút toán đảo do thay rule |
| **RT-05** | STO/transfer hoặc movement khác dùng chung account logic, **nếu nằm trong vùng tác động** | Kiểm rủi ro liên phân hệ có căn cứ |
| **RT-06** | Các case bị lỗi lần trước đã được sửa thực sự | Retest defect kết hợp regression scope |

Không chạy RT-05 chỉ vì có từ “STO” trong module; phải xác minh rule thực sự ảnh hưởng movement/account tương ứng. Ghi **baseline kỳ vọng**, kết quả trước/sau transport và dữ liệu kiểm; nếu ngày/giá/rate khác, cần giải thích trước khi gọi là regression failure.

### 5.5. UAT trên cùng luồng P2P

**Mục tiêu UAT-P2P-01:** đại diện phòng mua, kho và kế toán AP xác nhận quy trình làm việc thực tế phù hợp, không chỉ đạt phép tính 10.000.000 VND.

**Kịch bản business user thực hiện:**

1. **Buyer** tạo PO, gửi duyệt và nhận phản hồi; người không có quyền phê duyệt không tự duyệt được.
2. **Approver** nhận đúng cấp phê duyệt theo giá trị/nhóm mua, có thể duyệt hoặc từ chối với audit trail.
3. **Warehouse clerk** ghi GR đúng vị trí, có thể ghi nhận thiếu 2 chiếc và báo chênh lệch qua quy trình.
4. **AP clerk** nhập invoice, theo dõi PO–GR–invoice, biết cách xử lý payment block và gửi yêu cầu xử lý chênh lệch khi cần.
5. **Finance/process owner** kiểm sổ, công nợ, GR/IR và báo cáo dùng hàng ngày; xác nhận dữ liệu đáp ứng thao tác, quy định kiểm soát và yêu cầu thời hạn.

**PASS khi:** người nghiệp vụ được chỉ định xác nhận bằng chứng và acceptance criteria; các defect/limitation được xử lý hoặc chấp nhận theo quyền. Dù IT-P2P-01 PASS, UAT có thể FAIL nếu workflow gửi sai người, user thiếu quyền xem GR/IR hoặc cách xử lý thiếu hàng không đáp ứng SOP.

## 6. Mỗi nhóm test cần bằng chứng gì?

| Loại | Test evidence tối thiểu | Điểm cần quan sát |
|---|---|---|
| **Unit cấu hình** | Requirement/rule ID, dữ liệu condition, hình ảnh cấu hình hoặc cấu hình tham chiếu, màn hình output, FI/material doc nếu được kích hoạt | Input nào làm rule nào được chọn, output có đúng không |
| **Integration** | Document flow PO/SO/production → GR/GI → billing/invoice → FI/CO, logs, đối chiếu lượng/giá trị, lỗi nếu có | Mỗi mắt xích có thật, đúng reference và hạch toán |
| **Regression** | Build/transport, baseline test set, phạm vi ảnh hưởng, kết quả cũ và mới, defect liên quan, automation run nếu có | Hành vi trước đây có được giữ nguyên sau thay đổi |
| **UAT** | Kịch bản business, vai trò người thực hiện, kết quả thực tế, ảnh chứng minh, business sign-off, danh sách ngoại lệ được duyệt | Giải pháp có được chấp nhận để vận hành thực tế |

Bằng chứng nên lưu **mã chứng từ và năm tài chính**, company code/plant, thời gian, môi trường, người kiểm, kết quả và đường dẫn log/screenshot. Với dữ liệu nhạy cảm, áp dụng phân quyền và cách ẩn dữ liệu theo chính sách doanh nghiệp.

**Bằng chứng FAIL** cũng quan trọng: thông báo lỗi, actual value sai, bước tái hiện, system/client, transport và input cụ thể giúp phân loại lỗi. Một screenshot không ghi được số chứng từ hoặc thời điểm có thể không đủ để người khác tái hiện.

## 7. Cách thiết kế test case có thể kiểm tra được

Mẫu cho một case:

~~~text
Test ID:          IT-P2P-01
Test type:        Integration
Requirement:      R-P2P-01
System/client:    QA / <client>
Build/transport:  <version/transport được nhập>
Company/plant:    C100 / P100
Business roles:   Buyer, Warehouse, AP, FI reviewer
Preconditions:    Material, vendor, G/L, kỳ, quyền và dữ liệu test hợp lệ
Input:            RM-500; 50 chiếc; 200.000 VND/chiếc; kỳ 11/2026

Step 1:          Tạo/duyệt PO
Expected 1:      PO đúng vendor, amount 10.000.000, approval status

Step 2:          Post GR 50 chiếc
Expected 2:      Material document, tồn +50, FI đúng theo định giá

Step 3:          Post logistics invoice 50 chiếc
Expected 3:      AP 10.000.000, GR/IR clearing 10.000.000

Step 4:          Đối chiếu chứng từ và báo cáo
Expected 4:      GR/IR net 0, không trùng invoice, đúng C100/kỳ

Actual result:   <ghi số chứng từ, lượng, giá trị và trạng thái thực>
Evidence:        <PO / material / FI / invoice documents / screenshots>
Result:          PASS / FAIL / BLOCKED / NOT RUN / N/A
Defect ID:       <nếu có>
Tester/time:     <người thực hiện, ngày giờ>
~~~

**Lưu ý về trạng thái:**

- **PASS:** actual đúng expected, có chứng cứ phù hợp.
- **FAIL:** đã thực hiện và thấy hành vi khác expected.
- **BLOCKED:** không thực hiện được vì phụ thuộc chưa sẵn sàng (môi trường, master data, quyền, upstream defect); ghi blocker và owner.
- **NOT RUN:** chưa bắt đầu, không được gộp với PASS.
- **N/A:** đã xác minh case không áp dụng cho phạm vi/build; cần lý do và phê duyệt theo test strategy.

Một trường hợp test phải có **expected result độc lập** trước khi chạy; không sửa expected cho khớp actual sau khi phát hiện lỗi nếu chưa có change request hoặc xác nhận lại đặc tả.

## 8. Quy trình xử lý defect và mối liên hệ với retest/regression

### 8.1. Từ FAIL đến kết luận có thể kiểm chứng

1. **Ghi nhận:** defect ID, môi trường, build, dữ liệu, bước tái hiện, expected/actual, số chứng từ và log.
2. **Triage:** phân biệt lỗi cấu hình, master data, authorization, custom code, interface, cut-off, test script sai, hoặc thiếu requirement; xác định owner phù hợp.
3. **Đánh giá:** mức độ ảnh hưởng nghiệp vụ, ưu tiên xử lý, phạm vi rủi ro và workaround hợp lệ.
4. **Khắc phục:** thay đổi được phê duyệt; ghi transport, code commit/configuration hoặc master data change có liên quan.
5. **Retest:** chạy lại case lỗi bằng điều kiện tương đương; kiểm actual và các chứng từ/bút toán mới.
6. **Regression:** chạy các case liên quan theo impact analysis sau fix; lưu cả kết quả FAIL nếu phát hiện lỗi mới.
7. **Đóng:** QA/owner xác nhận theo quy định dự án; cập nhật requirement traceability, bằng chứng và release decision.

**Severity** phản ánh mức độ tác động (ví dụ sai bút toán giữa company code có thể rất nghiêm trọng), còn **priority** là thứ tự xử lý theo rủi ro, hạn và phụ thuộc. Hai khái niệm có thể liên quan nhưng không đồng nhất; dự án cần định nghĩa ngưỡng cụ thể.

### 8.2. Ví dụ phân loại lỗi

| Triệu chứng | Lỗi gốc có thể nằm ở đâu? | Nhóm test phát hiện phổ biến | Kết quả cần kiểm sau sửa |
|---|---|---|---|
| GR của RM-500 vào sai G/L | Valuation class/account determination/movement | Unit cấu hình hoặc integration | Correct G/L, FI debit/credit và quantity |
| PO có nhưng GR không post | Period, master data, stock status, quyền, config | Unit hoặc integration | GR material/FI documents đúng, PO history cập nhật |
| Invoice không clearing GR/IR đúng | PO–GR–IR mismatch, giá, tolerance, account mapping | Integration | Amount và AP/GR/IR đúng; không tạo invoice trùng |
| Sửa tax condition làm lệch sales invoice khác | Pricing/tax mapping dùng chung | Regression | Các billing liên quan vẫn đúng tax/AR/revenue |
| Nhân viên kho không xử lý được GR partial | Role/authorization/SOP hoặc màn hình nghiệp vụ | UAT | User đúng role xử lý thiếu hàng theo quy trình |
| Interface gửi lặp invoice sau retry | Idempotency/reference mapping và lỗi tích hợp | Integration/regression | Một nghiệp vụ một bộ chứng từ đích đúng |
| Settlement sản xuất không khớp CO | Cost object, WIP/variance/settlement profile | Integration/UAT tùy mục tiêu | Bút toán CO/FI và kỳ settlement khớp kỳ vọng |

Defect không phải lúc nào cũng do SAP sai: có thể test data bị thay đổi, cấu hình không thuộc phạm vi hoặc expected result dựa trên giả định sai. Tuy nhiên, việc **cập nhật expected** chỉ hợp lệ sau khi đã xác minh requirement/design và lưu quyết định của người chịu trách nhiệm.

## 9. Phân tích tác động để chọn regression

Khi có transport hoặc fix, xác định:

- **Đối tượng sửa:** configuration node, pricing procedure, account determination, workflow, enhancement, mapping, interface, report hoặc quyền.
- **Điểm gọi/chia sẻ:** cùng valuation class, sales area, tax code, movement, company code, plant, document type, user role; các nhánh nghiệp vụ dùng chung cơ chế.
- **Chiều dữ liệu:** company code khác, tiền tệ khác, material type khác, ngày hiệu lực/kỳ, batch và UoM.
- **Luồng downstream:** thay đổi MM có thể làm FI/CO hoặc báo cáo đổi; thay đổi SD có thể ảnh hưởng AR, revenue, tax, delivery; thay đổi PP có thể ảnh hưởng GI/GR, tồn, cost settlement.
- **Mức rủi ro:** số tiền, tần suất, nghĩa vụ pháp lý, khả năng đảo/hủy, quy trình kiểm soát trọng yếu và mức độ dễ phát hiện sau go-live.

Một ma trận lựa chọn đơn giản:

| Thay đổi | Kiểm trực tiếp | Regression có cơ sở | Chưa cần chạy nếu không có liên hệ kỹ thuật/nghiệp vụ |
|---|---|---|---|
| Sửa GR account determination | UT-MM-FI-01 và retest defect | P2P với GR/invoice, return, movement chung rule | Toàn bộ SD pricing ở sales area không dùng cấu hình này |
| Sửa tax condition SD | Unit check điều kiện thuế | Sales order → billing → FI, credit memo và các customer/material cùng tax logic | PP routing không liên quan tax |
| Thay workflow mua hàng | Unit rule cấp duyệt | PO approval, phân quyền, tích hợp GR sau phê duyệt, UAT với approver | Các account mà workflow không chạm tới |
| Thay material UoM conversion | Kiểm conversion master | PO/GR/invoice, sales/delivery và sản xuất có dùng cùng UoM | Những vật tư khác không dùng quy đổi này |
| Sửa interface invoice | Mapping/validation unit và lỗi cụ thể | Message gửi thành công/lỗi/retry, AP/FI downstream, duplicate protection | Chức năng kho độc lập không nhận dữ liệu từ interface đó |

Hãy ghi **vì sao mỗi case được chọn hoặc loại trừ**, vì kết quả regression có ý nghĩa khi phạm vi có thể bảo vệ được trước câu hỏi của business owner hoặc auditor.

## 10. Kiểm soát môi trường, dữ liệu và các ngoại lệ kiểm thử

### 10.1. Tránh kết quả PASS sai

**Cấu hình khác môi trường:** test trên DEV thành công nhưng transport chưa nhập QA/UAT; cần ghi system, client, transport version, timestamp và dependency.

**Dữ liệu test lặp lại:** chạy lại PO–GR–invoice có thể tạo AP và stock khác lần đầu. Dùng dữ liệu riêng cho từng lần chạy hoặc reset theo quy trình, không hủy chứng từ bằng cách xóa bảng dữ liệu. Khi dùng master chung, kiểm tra thay đổi có ảnh hưởng các test song song.

**Sai kỳ:** một test kỳ 11/2026 có thể không post được nếu kỳ đã đóng; đó là **blocker môi trường** nếu test yêu cầu kỳ mở, hoặc **PASS của negative case** nếu chủ đích kiểm điều kiện chặn kỳ. Không đổi cách phân loại sau khi chạy cho thuận lợi báo cáo.

**Quyền quá rộng:** chạy SIT bằng user cấu hình có thể bỏ qua bước approve; UAT cần người đúng business role và xác nhận cả trường hợp không đủ quyền.

**Interface chạy bất đồng bộ:** nhận request chưa chắc đã tạo accounting document. Kiểm trạng thái business processing, document đích, retry và thời điểm đồng bộ trước khi PASS.

**Ảnh chụp chỉ hiện giao diện:** lưu cả document reference, dữ liệu và bút toán FI/CO ở bước cần kiểm. Có màn hình báo “posted” nhưng trường hợp test vẫn FAIL vì sai company code, tax hoặc account.

### 10.2. Bằng chứng và phân quyền

- Chạy trong môi trường kiểm thử được phép; test dữ liệu nhạy cảm nên được ẩn hoặc thay bằng dữ liệu giả theo chính sách.
- Tách người tạo chứng từ, người duyệt và người xác nhận nghiệm thu nếu segregation of duties yêu cầu.
- Các bài test trả hàng, credit memo, reversal hoặc xử lý lỗi phải được thiết kế để không gây ảnh hưởng lô/kỳ của bài test khác.
- Khi kết quả thay đổi sau sửa, lưu **trước/sau** theo đúng test ID, run ID và build; không thay thế bằng ảnh chụp cuối cùng thiếu lịch sử.

## 11. Entry criteria, exit criteria và vai trò ký xác nhận

| Nhóm | Entry criteria tối thiểu thường gặp | Exit criteria tối thiểu thường gặp | Người chấp nhận theo trách nhiệm |
|---|---|---|---|
| **Unit cấu hình** | Requirement/rule được duyệt; customizing và dữ liệu tối thiểu có sẵn | Case positive/negative được kiểm; output của rule khớp đặc tả; defect được phân loại | Functional lead/config owner |
| **Integration/SIT** | Các module/interface phụ thuộc sẵn sàng; master data và system ổn định | Luồng đầu cuối PASS theo tiêu chí; chứng từ và FI/CO reconcile; critical defect đã xử lý/được quyết định | Integration lead/test manager cùng module owners |
| **Regression** | Có thay đổi, baseline và impact analysis; build/transport đã xác nhận | Các case được chọn đạt; không có lỗi hồi quy vượt ngưỡng cho release | Test lead/release owner |
| **UAT** | Kịch bản business, user roles, test data, training/hướng dẫn và tiêu chí chấp nhận sẵn sàng | Key users thực hiện; các yêu cầu trọng yếu được chứng minh; ngoại lệ và workaround được duyệt | **Business process owner / người có thẩm quyền nghiệp vụ** |

Các ngưỡng như “không còn Sev-1/Sev-2”, tỷ lệ PASS hay số lượng defect được chấp nhận phải **được định nghĩa trước trong test strategy và release policy**. Không áp một con số cố định cho mọi dự án. Khi có defect còn mở, cần mô tả tác động, owner, workaround, thời điểm xử lý và người chấp thuận; không tự chuyển trạng thái PASS để kịp go-live.

## 12. Ma trận test tổng hợp theo phân hệ SAP

| Mã test | Nội dung và expected result | Nhóm kiểm ưu tiên | Bằng chứng cần có |
|---|---|---|---|
| **UT-01** | GR của vật tư thuộc valuation class A chọn đúng G/L | Unit cấu hình | Rule, material/valuation, FI document |
| **UT-02** | SD condition xác định đúng đơn giá và thuế với dữ liệu nguồn | Unit cấu hình | Pricing analysis và condition records |
| **UT-03** | Validation FI chặn account assignment không hợp lệ | Unit cấu hình | Input và lỗi có thể tái hiện |
| **IT-01** | PO → GR → invoice → AP/GR/IR khớp | Integration | PO history, material, FI, invoice |
| **IT-02** | SO → delivery/PGI → billing → AR/revenue khớp | Integration | Document flow, delivery, billing, FI |
| **IT-03** | Production order → goods movement → settlement xử lý đúng | Integration | Order, material docs, CO/FI |
| **IT-04** | Cross-company STO và công nợ nội bộ khớp theo cấu hình | Integration | STO, delivery/GR, billing, AR/AP, FI |
| **RT-01** | Sau thay GR account determination, P2P và các movement liên quan không đổi ngoài yêu cầu | Regression | Impact matrix, expected/actual trước/sau |
| **RT-02** | Sau sửa tax pricing, invoice và credit memo trước đây vẫn đúng | Regression | Billing/tax/FI baseline |
| **RT-03** | Sau interface fix, retry không tạo chứng từ trùng | Regression | Message log và tài liệu đích |
| **UAT-01** | Mua hàng, kho, AP xử lý được nhận đủ/nhận thiếu theo vai trò | UAT | Biên bản business user, report và approval |
| **UAT-02** | Sales user xử lý order, delivery, billing block và claim theo SOP | UAT | Role evidence, workflow, signed acceptance |
| **UAT-03** | Finance owner thực hiện đối chiếu khóa sổ và duyệt ngoại lệ | UAT | G/L, GR/IR, AR/AP, báo cáo, sign-off |

Ma trận này là ví dụ thiết kế **phạm vi**, chưa phải bằng chứng hệ thống thật đã PASS. Trong dự án thực, bổ sung scenario ID, requirement reference, variant âm, company code/plant, kết quả kiểm và tệp evidence cho từng dòng.

## 13. Báo cáo kết quả và quyết định nghiệm thu

Một báo cáo kiểm thử ngắn có thể dùng:

~~~text
Project / Release:  <mã dự án và phiên bản>
System / Client:   <môi trường và client>
Scope:             SAP MM–FI P2P / <luồng khác>
Test cycle:        SIT-02 / REG-03 / UAT-01
Transport / Build: <số và thời điểm áp dụng>

Execution:
  Planned:          <số>
  Executed:         <số>
  PASS:             <số>
  FAIL:             <số>
  BLOCKED:          <số>
  NOT RUN:          <số>
  N/A:              <số + lý do>
  Defects open:     <theo mức độ và owner>

Requirement:       <ID và acceptance criteria>
Test evidence:     <test case ID -> PO/GR/IR/FI docs và screenshots/logs>
Reconciliation:    <quantity/value/account/company/period PASS hoặc EXCEPTION>
Regression scope:  <impact analysis, selected/excluded, baseline>
Business sign-off: <process owner, quyết định, ngoại lệ có phê duyệt>
Next action:       <fix/retest/regression/UAT follow-up và owner>
~~~

**Không dùng “100% executed” thay cho “100% PASS”.** Ví dụ chạy 20/20 case nhưng có 3 FAIL và 2 BLOCKED thì tỷ lệ **đã chạy** không nói rằng giải pháp được chấp nhận. Cũng không dùng một chữ ký UAT để phủ nhận những lỗi hạch toán trọng yếu chưa xử lý; chấp nhận phải dựa trên tiêu chí nghiệp vụ và chính sách release đã duyệt.

## 14. Câu hỏi tự kiểm tra

**Câu 1.** Functional consultant kiểm riêng rule chọn G/L của GR và đối chiếu FI document. Đây ưu tiên là nhóm test nào? Kết quả PASS có đủ chứng minh invoice receipt đã đúng không?

**Câu 2.** Một PO 50 chiếc giá 200.000 VND/chiếc được GR 50 và invoice 50. Bỏ qua thuế/chi phí khác, GR/IR thuần và AP sau khi invoice được post đúng theo giả định là bao nhiêu?

**Câu 3.** Sau khi sửa account determination, tester chạy lại lỗi ban đầu và PASS. Có thể kết luận toàn bộ regression PASS ngay không?

**Câu 4.** SIT của quy trình mua hàng PASS với tài khoản tester có toàn quyền, nhưng nhân viên kho ở UAT không có quyền ghi GR. Dự án nên xử lý thế nào?

**Câu 5.** PO 50 chiếc, GR 48, invoice 50, tổng chênh hai chiếc = 400.000 VND. Có thể khẳng định SAP mặc định chặn mọi invoice như thế không?

**Câu 6.** Một regression run có 15 PASS, 2 FAIL, 1 BLOCKED, 2 NOT RUN. Có được ghi “20 case PASS” không? Bằng chứng bổ sung nào cần để đề nghị release?

**Gợi ý tự đối chiếu:**

1. **Unit test cấu hình**, vì tập trung vào một quy tắc account determination. Chưa chứng minh invoice/AP hoặc các bước end-to-end.
2. Với giả định của bài: **GR/IR net = 0 VND**, **AP = 10.000.000 VND**; tồn kho tăng 50 chiếc, trị giá 10.000.000 VND theo mô hình đơn giản.
3. **Không.** Retest xác nhận lỗi cũ đã sửa; cần chạy các case có nguy cơ bị ảnh hưởng và lưu regression evidence.
4. **UAT FAIL/EXCEPTION**, xác định thiếu role, authorization hoặc thiết kế quy trình; sửa theo phê duyệt, retest và đánh giá regression liên quan.
5. **Không.** Cách chặn/ghi nhận tùy tolerance, invoice block và customizing; cần kiểm expected đã được phê duyệt.
6. **Không.** Có **15 PASS, 2 FAIL, 1 BLOCKED, 2 NOT RUN**. Cần impact/severity, owner, remediation/retest, regression coverage và quyết định chấp nhận theo release criteria.

**Điểm cần nhớ:** unit test cấu hình trả lời **“một quy tắc có đúng?”**; integration test trả lời **“các bước và phân hệ có nối đúng?”**; regression test trả lời **“thay đổi mới có làm hỏng hành vi cũ?”**; UAT trả lời **“người nghiệp vụ có chấp nhận dùng trong thực tế?”**. Với SAP_FUNCTIONAL, mỗi câu trả lời phải dựa trên **dữ liệu chủ, chứng từ nguồn, trạng thái giao dịch và bút toán FI/CO có thể đối chiếu**, cùng người chịu trách nhiệm xác nhận.
