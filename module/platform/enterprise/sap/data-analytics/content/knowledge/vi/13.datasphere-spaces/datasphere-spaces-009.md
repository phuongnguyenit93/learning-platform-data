# Kiểm tra phụ thuộc trước khi triển khai đối tượng

> **Trọng tâm bài học:** Chứng minh gói thay đổi Datasphere đã bao quát đúng nguồn, quan hệ phụ thuộc và sản phẩm tiêu thụ trước khi đề nghị triển khai. **Nguyên tắc cốt lõi:** Tách phạm vi thay đổi, prerequisite và consumer; chỉ nhận kết luận khi định nghĩa, tập khóa, số có đơn vị cùng danh tính đều có bằng chứng, không dựa vào một lần deploy hay một tổng tiền khớp.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Tách bản định nghĩa đang sửa, bản đã triển khai, bản dữ liệu và hợp đồng báo cáo.
- Lần ngược nguồn, lần xuôi đối tượng chịu tác động và nhận ra quan hệ không nằm trên đường cộng tiền.
- Khoanh phạm vi thay đổi đã duyệt, phát hiện bản sửa không liên quan có thể đi cùng một lượt.
- Đối chiếu schema, khóa, dấu, tiền tệ, chiều mô tả và phạm vi người dùng trước–sau.
- Viết điều kiện dừng, trình tự kiểm chứng và phương án trở về trạng thái được chấp nhận.
- Phân biệt kiểm tính toán trên fixture với kiểm runtime thực sự trên một tenant được phép.

## 1. Bối cảnh và giới hạn thực hành

Trong chương **Không gian Datasphere** của SAP Data Analytics, bước kiểm tra phụ thuộc nối thiết kế đối tượng với trách nhiệm vận hành. Bạn không chỉ hỏi “view này còn thiếu bảng nào?”, mà còn hỏi “những người nào và số liệu nào bị ảnh hưởng nếu phiên bản này thay đổi?”. Sản phẩm cần lập là một hồ sơ quyết định, không phải danh sách nút bấm.

**Toàn bộ đối tượng, tài khoản, chứng từ, lịch và nhãn phiên bản trong bài là giả lập.** Không có kết nối SAP thật, lệnh deploy, xóa đối tượng, sửa quyền hay truy cập thông tin xác thực. Các bước trên giao diện chỉ là danh sách bằng chứng cần được người có thẩm quyền thu trong một lượt thử riêng. Chương trình tham chiếu chỉ xử lý hằng số trong bộ nhớ.

Trong một dự án thật, chỉ làm các kiểm tra đã được phê duyệt trên đúng môi trường và đúng phạm vi. Gặp nút Unauthorized hoặc không có quyền xem một phụ thuộc thì ghi khoảng trống bằng chứng và chuyển chủ sở hữu; không tìm đường khác để đọc nó. Không gửi mật khẩu, token, dữ liệu thật hoặc toàn bộ log vào hồ sơ.

## 2. Bốn thứ có thể mang cùng tên nhưng không cùng trạng thái

### 2.1. Bản định nghĩa, runtime, dữ liệu và hợp đồng

Theo [Saving and Deploying Objects của SAP](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/saving-and-deploying-objects-7c0b560.md), Save lưu thiết kế; Deploy đưa định nghĩa sang runtime. Khi triển khai, sản phẩm còn xem xét trạng thái các nguồn trong lineage. Vì vậy cần rà cả thay đổi nguồn có thể được đưa đi cùng, không chỉ đối tượng được chọn. Đây không phải cơ chế tự nghiệm thu báo cáo phía sau.

Bảng sau là cách tổ chức hồ sơ của bài, không phải một bảng trạng thái bổ sung do SAP cung cấp:

| Lớp bằng chứng | Câu hỏi phải trả lời | Ví dụ trong bài |
|---|---|---|
| Định nghĩa đang sửa | Chính xác logic, schema, dependency nào sẽ thay đổi? | Bản NORM-C09 thêm cờ chất lượng |
| Runtime được chấp nhận | Định nghĩa nào đang phục vụ đường đọc đã duyệt? | Bộ NORM-B0 / FACT-B0 / AM-B0 |
| Dữ liệu được quan sát | Đã chốt snapshot, kỳ, trạng thái và loại tiền nào? | S1, năm 2026, kỳ 011, POSTED |
| Hợp đồng tiêu thụ | Người nào được thấy gì và measure có nghĩa gì? | U_A chỉ A100; NET theo từng currency |

Một object có nhãn Deployed không tự trả lời ba hàng còn lại. Nó có thể đọc dữ liệu nguồn mới, được dùng qua một danh tính khác hoặc bị công cụ tiêu thụ tổng hợp khác ý định. Ngược lại, nguồn có bộ số đúng nhưng định nghĩa ở đích chưa khớp cũng chưa đủ.

Các mã NORM-B0, NORM-C09 hay HIER-H1 trong bài là **nhãn hồ sơ học tập**, không phải số version do SAP tự sinh và cũng không phải checksum. Khi làm thật, dùng ID/version cùng bản đối chiếu định nghĩa đã được phép lưu, không tự tạo một “hash xác nhận” chưa tính.

### 2.2. Cách đọc trạng thái mà không kết luận quá mức

Trong màn hình sản phẩm, ghi nguyên nhãn quan sát và thời điểm; tên hoặc biểu tượng có thể khác theo phiên bản. Tài liệu SAP về Save/Deploy phân biệt đối tượng chưa triển khai, thay đổi chờ triển khai và lỗi ở thiết kế hoặc runtime. Hồ sơ dưới đây chỉ diễn giải tác động cần điều tra:

| Quan sát | Cách xử lý trong bài kiểm phụ thuộc |
|---|---|
| Chưa có runtime | Xác nhận đây có phải đối tượng mới thuộc gói đã duyệt không |
| Có thay đổi chờ đưa sang runtime | So định nghĩa đang sửa với bản được chấp nhận; kiểm chủ sở hữu |
| Lỗi thiết kế | Dừng đề nghị triển khai nhánh đó, thu thông báo và đối tượng liên quan |
| Lỗi runtime | Dừng chấp nhận sản phẩm bị ảnh hưởng; xác minh phần nào còn sử dụng được |
| Runtime và thiết kế khớp | Tiếp tục kiểm dữ liệu, ngữ nghĩa, quyền và đường tiêu thụ |
| Chỉ có ảnh cũ | Chưa xác nhận trạng thái hiện tại; không suy diễn từ lần kiểm trước |

“Đã lưu”, “đã import”, “đã deploy”, “đã nạp dữ liệu”, “đã nghiệm thu” và “đã công bố cho người dùng” là các kết quả khác nhau. Không đổi chúng thành một cột PASS duy nhất.

### 2.3. Ba thời điểm của cùng một hồ sơ

Hồ sơ DEP-09 dùng các mốc giả lập có múi giờ:

- 19:50 ngày 18/12/2026, UTC+07: chốt danh sách định nghĩa được phép xem xét.
- 20:00 cùng ngày: cổng quyết định trước cửa sổ thử nghiệm.
- 20:30 cùng ngày: thời điểm dự kiến kiểm lại; chỉ có ý nghĩa nếu lượt thử đã được duyệt riêng.

Mốc trên không phải lịch đã đặt trên SAP. Một kiểm tra lúc 19:50 mất hiệu lực nếu đến 19:58 có người sửa nguồn liên quan. “Không ai sửa thêm” phải có căn cứ quản lý thay đổi, không phải giả định vì nhóm đang họp.

## 3. Đồ thị nào trả lời câu hỏi nào?

### 3.1. Đường dữ liệu và quan hệ phụ thuộc không đồng nhất

[Tài liệu Impact and Lineage Analysis](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/impact-and-lineage-analysis-9da4892.md) phân biệt Data Analysis với Dependency Analysis; chế độ sau bổ sung liên kết association và data access control. Phân tích cột cũng có giới hạn theo loại đối tượng. Đồ thị không đi tiếp được hoặc hiện Unauthorized là giới hạn bằng chứng, không phải bằng chứng rằng phía sau không còn gì.

Áp dụng vào công việc:

- **Lần ngược:** muốn đầu ra tính được cần những nguồn, cột, tham số, đối tượng mô tả hay chính sách nào?
- **Lần xuôi:** thay đổi ở đối tượng đang sửa có thể chạm các fact, view, analytic model, workbook hoặc quy trình nhận dữ liệu nào?
- **Theo cột:** NET đi từ đâu, đổi tên ở đâu, được dùng trong biểu thức nào?
- **Theo ngữ nghĩa:** thay hierarchy hay text có làm drill-down đổi kết quả dù NET không đổi không?
- **Theo trách nhiệm:** ai xác nhận được dependency mà người chuẩn bị hồ sơ không được xem?

Không có một hình duy nhất thay thế toàn bộ câu trả lời. Các bản xuất, workbook và hợp đồng ngoài tenant cần được ghi trong danh mục tiêu thụ của dự án; không giả định tất cả đều xuất hiện trong một sơ đồ kỹ thuật.

### 3.2. Quy ước mũi tên của tình huống

Trong bài, mũi tên **A → B nghĩa là B sử dụng hoặc cần A**. Quy ước được ghi ngay trên hồ sơ để tránh đọc đảo hướng.

```mermaid
flowchart TD
    S["STG_DOC: chứng từ S1"] --> N["V_DOC_NORM: chuẩn hóa"]
    N --> F["F_DOC_SEC: fact được bảo vệ"]
    P["V_PERM_COMPANY: chính sách đã duyệt"] --> D["DAC_COMPANY"]
    D --> F
    T["TEXT_PRODUCT: tên theo ngôn ngữ"] --> I["DIM_PRODUCT"]
    H["HIER_PRODUCT: phân loại tại ngày chốt"] --> I
    I --> A["AM_DOC_CTRL: analytic model"]
    F --> A
    F --> V["V_DOC_AUDIT: đầu ra đối soát"]
    A --> C["SAC / workbook: đường tiêu thụ đã duyệt"]
    V --> E["Hồ sơ đối soát chứng từ"]
```

Đây là **đồ thị hợp đồng của fixture**, không phải ảnh chụp graph hay kế hoạch thực thi của một tenant. Cạnh TEXT/HIER biểu diễn quan hệ mà sản phẩm tiêu thụ cần kiểm; không khẳng định mọi truy vấn đều vật lý join toàn bộ chiều. Các ca yêu cầu text/hierarchy được thử riêng.

Một vòng lặp trong danh sách dependency cần được điều tra ở cấp thiết kế trước khi lập thứ tự. Không cắt bỏ một cạnh chỉ để chương trình sắp thứ tự chạy xong.

### 3.3. Mỗi cạnh cần nhiều hơn tên hai đầu

Ví dụ một dòng trong sổ dependency:

| Thuộc tính | Giá trị hồ sơ |
|---|---|
| Từ / đến | TEXT_PRODUCT → DIM_PRODUCT |
| Kiểu quan hệ | Text theo PRODUCT + LANG |
| Định danh đầy đủ | Tenant giả lập LAB-QA, space REF_PRODUCT, object TEXT_PRODUCT |
| Điều kiện chấp nhận | Tối đa một text cho mỗi PRODUCT/LANG của fixture |
| Người xác nhận | Chủ master data của case |
| Bằng chứng | Bảng text T1, kết quả kiểm số khớp, ca thiếu P9 |
| Khi thay đổi | Kiểm text, số lần xuất hiện fact và drill-down trên cùng S1 |
| Phần chưa chứng minh | Chưa có runtime SAP hoặc phép đo dữ liệu lớn |

Không ghi “phụ thuộc bảng sản phẩm” rồi bỏ mất ngôn ngữ. Khóa thiếu một thành phần có thể không làm lỗi cú pháp nhưng làm nở dòng và tiền.

## 4. Sản phẩm mẫu: hồ sơ trước triển khai DEP-09

### 4.1. Yêu cầu thay đổi có phạm vi nhỏ

Nhóm phân tích muốn bổ sung khả năng quan sát chất lượng NET và hiển thị COST/MARGIN trong analytic model, nhưng **không thay đổi hợp đồng NET** của các báo cáo đang dùng. Trên fixture gốc, NET không thiếu nên cờ chất lượng đều hợp lệ. Khi một ca độc lập đặt NET thành NULL, cổng dữ liệu phải thể hiện chưa đủ, không âm thầm thay bằng 0.

Phạm vi C09 được đề nghị:

1. V_DOC_NORM thêm cờ chất lượng, giữ khóa, bộ lọc và số NET/COST có dấu.
2. F_DOC_SEC truyền cờ và COST, giữ chính sách theo công ty.
3. AM_DOC_CTRL khai thác COST và tính MARGIN = NET − COST tại cùng đơn vị.
4. V_DOC_AUDIT và các consumer NET cũ được **kiểm hồi quy**, không tự sửa hợp đồng của chúng.
5. Không đổi text, hierarchy, chính sách công ty hay mốc nguồn.

Chỉ bổ sung một cột không có nghĩa mọi consumer sẽ thấy hoặc hiểu đúng nó. Cần chốt đối tượng nào phải truyền cột, đối tượng nào cố ý không đổi và bên nào tính MARGIN.

### 4.2. Manifest trước quyết định

| Object | Chủ của case | Bản runtime được chấp nhận | Bản định nghĩa đang xem | Tình trạng hồ sơ |
|---|---|---|---|---|
| STG_DOC | Chủ nguồn | SRC-S1 | SRC-S1 | Không đổi |
| V_DOC_NORM | Nhóm chuẩn hóa | NORM-B0 | NORM-C09 | Thay đổi C09 đã rà soát |
| TEXT_PRODUCT | Chủ master | TEXT-T1 | TEXT-T1 | Không đổi |
| HIER_PRODUCT | Chủ master | HIER-H1 | HIER-H2 | **Thay đổi ngoài C09, chưa duyệt** |
| DIM_PRODUCT | Nhóm dimension | DIM-D1 | DIM-D1 | Không chủ ý đổi |
| V_PERM_COMPANY | Chủ chính sách | PERM-P1 | PERM-P1 | Không đổi |
| DAC_COMPANY | Quản trị dữ liệu | DAC-A1 | DAC-A1 | Không đổi |
| F_DOC_SEC | Nhóm mô hình | FACT-B0 | FACT-C09 | Thay đổi C09 đã rà soát |
| AM_DOC_CTRL | Chủ báo cáo | AM-B0 | AM-C09 | Thay đổi C09 đã rà soát |
| V_DOC_AUDIT | Chủ đối soát | AUDIT-B0 | AUDIT-B0 | Đối tượng phía sau phải thử lại |

Đề xuất ban đầu chỉ ghi ba tên NORM, FACT và AM. Nhưng manifest phát hiện HIER-H2 đang chờ ở một nhánh liên quan: P2 bị chuyển từ HARDWARE sang SERVICE. Thay đổi đó không thuộc yêu cầu và chưa được chủ báo cáo chấp thuận.

**Kết luận tại cổng đầu tiên: chưa cho phép triển khai gói như đang đứng.** Cần chủ master xử lý trạng thái HIER theo quy trình thay đổi; sau đó xác minh lại bộ định nghĩa hiệu lực. Không tự hoàn nguyên công việc của người khác hay bấm triển khai để “xem có đi cùng không”.

Việc đưa nguồn chưa triển khai vào phạm vi rà soát dựa trên hành vi sản phẩm đã dẫn ở mục 2. Danh sách chính xác ở runtime phải được xác nhận trên đúng loại đối tượng và phiên bản. Bộ đóng phụ thuộc của bài là **checklist bảo thủ phục vụ review**, không là mã mô phỏng đầy đủ cơ chế deploy SAP.

### 4.3. Ba tập đối tượng phải giữ riêng

| Tập | Trong DEP-09 | Mục đích |
|---|---|---|
| Thay đổi được phép | NORM-C09, FACT-C09, AM-C09 | Đối chiếu chính xác nội dung C09 |
| Prerequisite cần xác nhận | STG, TEXT, HIER, DIM, PERM, DAC và các nguồn của chúng | Đảm bảo nguồn đúng định nghĩa, trạng thái và phạm vi |
| Bị ảnh hưởng cần nghiệm thu | AM, AUDIT, đường SAC/workbook và sản phẩm đối soát | Chứng minh consumer không bị hỏng hoặc đổi nghĩa |

AUDIT không phải tiền đề để tính AM trong graph đã cho. Tuy vậy, đổi nguồn chung F_DOC_SEC vẫn khiến AUDIT là đối tượng phải thử hồi quy. “Không nằm trong gói sửa” không có nghĩa “không chịu tác động”.

Ngược lại, prerequisite có trong graph chưa chắc cần một lần deploy mới nếu runtime của nó đã đúng. Không tăng phạm vi thay đổi bằng cách sửa mọi object đang nhìn thấy.

## 5. Fixture chứng từ và bộ số không được đổi

### 5.1. Hợp đồng của bộ S1

Fixture dùng nguồn SYN, client 100, ledger 0L, năm tài chính 2026, kỳ 011, trạng thái POSTED. Khóa dòng đầy đủ là nguồn/client/ledger/công ty/năm/chứng từ/item. LINE_ID chỉ là bí danh thuận tiện trong bài, không thay thế quy tắc khóa SAP thực tế.

- U_A: chỉ A100.
- U_AB: A100 và B200.
- C300 không thuộc hai phạm vi.
- Không quy đổi tiền; EUR và USD được giữ riêng.
- NET và COST có dấu; MARGIN = NET − COST.
- Dòng 0 có thật vẫn phải được giữ.
- S1 cố định cho phép so trước–sau C09.
- Kỳ 011 là mã kỳ tài chính, không tự suy từ tháng trên ngày chứng từ.

| LINE_ID | COMPANY | FY | PERIOD | STATE | DOCUMENT | ITEM | PRODUCT | CURRENCY | NET | COST |
|---|---|---:|---|---|---|---|---|---|---:|---:|
| L01 | A100 | 2026 | 011 | POSTED | D100 | 10 | P1 | EUR | 1000 | 600 |
| L02 | A100 | 2026 | 011 | POSTED | D100 | 20 | P2 | EUR | 250 | 150 |
| L03 | A100 | 2026 | 011 | POSTED | D101 | 10 | P1 | EUR | -100 | -60 |
| L04 | A100 | 2026 | 011 | POSTED | D102 | 10 | P9 | EUR | 0 | 0 |
| L05 | A100 | 2026 | 011 | POSTED | D103 | 10 | P2 | USD | 80 | 50 |
| L06 | A100 | 2026 | 011 | POSTED | D104 | 10 | P1 | EUR | 350 | 210 |
| L07 | B200 | 2026 | 011 | POSTED | E100 | 10 | P1 | EUR | 600 | 360 |
| L08 | B200 | 2026 | 011 | POSTED | E101 | 10 | P2 | EUR | -50 | -30 |
| L09 | B200 | 2026 | 011 | POSTED | E102 | 10 | P3 | USD | 40 | 25 |
| L10 | B200 | 2026 | 011 | POSTED | E103 | 10 | P9 | EUR | 150 | 90 |
| L11 | C300 | 2026 | 011 | POSTED | X100 | 10 | P1 | EUR | 900 | 540 |
| L12 | A100 | 2025 | 011 | POSTED | Y100 | 10 | P1 | EUR | 700 | 420 |
| L13 | A100 | 2026 | 011 | DRAFT | Z100 | 10 | P2 | EUR | 999 | 600 |
| L14 | A100 | 2026 | 012 | POSTED | N100 | 10 | P3 | EUR | 100 | 60 |

Các hàng ngoài phạm vi là dữ kiện cho ca biên; không được xóa khỏi fixture để phép thử tự trở nên đúng. Bốn điều kiện công ty/năm/kỳ/trạng thái phải được nhìn riêng.

### 5.2. Text và hierarchy tại ngữ cảnh T1/H1

| PRODUCT | LANG | TEXT |
|---|---|---|
| P1 | vi | Máy bơm |
| P1 | en | Pump |
| P2 | vi | Van |
| P2 | en | Valve |
| P3 | vi | Dịch vụ |

P9 thiếu text. Trong hợp đồng case, giữ fact P9 và cờ MISSING_TEXT, không chuyển thành inner join để “làm sạch”.

| PRODUCT | H1, bản được chấp nhận | H2, bản sửa ngoài C09 |
|---|---|---|
| P1 | HARDWARE | HARDWARE |
| P2 | HARDWARE | SERVICE |
| P3 | SERVICE | SERVICE |
| P9 | UNASSIGNED | UNASSIGNED |

H1/H2 ở đây là **mapping phân loại giả lập đã chốt tại ngày kiểm**, không phải toàn bộ cấu hình hierarchy SAP. Không suy rằng đổi key date tự tương đương đổi định nghĩa. Trên hệ thống thật cần ghi hierarchy/version/ngày tham chiếu, membership và phạm vi quyền tương ứng.

### 5.3. Kết quả chuẩn trước và sau C09 hợp lệ

| Persona / nhóm | Dòng | Chứng từ | NET | COST | MARGIN |
|---|---:|---:|---:|---:|---:|
| U_A / EUR | 5 | 4 | 1500 | 900 | 600 |
| U_A / USD | 1 | 1 | 80 | 50 | 30 |
| U_AB / EUR | 8 | 7 | 2200 | 1320 | 880 |
| U_AB / USD | 2 | 2 | 120 | 75 | 45 |

Tổng số dòng/chứng từ theo persona: U_A = 6/5; U_AB = 10/9. Số chứng từ theo nhóm tiền không phải công thức chung để cộng ra số chứng từ toàn bộ vì một chứng từ thật có thể được biểu diễn qua nhiều nhóm; fixture này tình cờ không có giao thoa tiền tệ trong cùng chứng từ.

Tại U_AB/EUR, NET dương = 2350, NET âm = -150, NET ròng = 2200, tổng trị tuyệt đối = 2500. Các phép đo cùng hữu ích nhưng không thay so giá trị theo khóa. Không cộng EUR và USD thành “2320 tiền”.

| U_AB / phân loại H1 | CURRENCY | NET | COST | MARGIN |
|---|---|---:|---:|---:|
| HARDWARE | EUR | 2050 | 1230 | 820 |
| UNASSIGNED | EUR | 150 | 90 | 60 |
| HARDWARE | USD | 80 | 50 | 30 |
| SERVICE | USD | 40 | 25 | 15 |

Hai dòng P9, gồm L04 bằng 0 và L10 bằng 150 EUR, phải còn. Thiếu text và chưa phân loại là ngoại lệ master data có thể nhìn thấy; không phải lý do bỏ fact khỏi bộ kiểm tiền.

## 6. Biến thể làm lộ dependency bị bỏ sót

Mỗi biến thể dưới đây bắt đầu từ S1/T1/H1 gốc, **không cộng dồn**.

### 6.1. HIER-H2 đi ngoài phạm vi nhưng grand total vẫn đúng

Nếu P2 chuyển sang SERVICE, U_AB vẫn 10 dòng, NET EUR 2200 và USD 120. Tuy nhiên:

| Nhóm H2 của U_AB | CURRENCY | NET |
|---|---|---:|
| HARDWARE | EUR | 1850 |
| SERVICE | EUR | 200 |
| UNASSIGNED | EUR | 150 |
| SERVICE | USD | 120 |

Riêng EUR có 200 chuyển từ HARDWARE sang SERVICE; USD có 80 chuyển tương tự. Chỉ kiểm tổng tiền theo currency sẽ bỏ sót thay đổi phân loại. Gói C09 đã hứa không đổi chiều, nên ca này **không đạt hợp đồng**, dù một kế hoạch thay hierarchy khác trong tương lai có thể hợp lệ sau phê duyệt.

Căn cứ bác bỏ là sự khác biệt với H1 và phạm vi C09, không phải nhận định rằng SERVICE luôn sai cho P2. Người kiểm không tự quyết chính sách phân loại thay chủ nghiệp vụ.

### 6.2. Thêm chiều text nhưng ghép thiếu LANG

Một truy vấn kiểm thử yêu cầu tên sản phẩm, dùng left join text trên PRODUCT mà thiếu LANG. P1/P2 có hai ngôn ngữ nên các fact tương ứng lặp. Kỳ vọng của biến thể:

- U_A: 11 dòng; NET EUR 3000, USD 160.
- U_AB: 17 dòng; NET EUR 4250, USD 200.
- Khóa fact vẫn có thể đủ sáu hoặc mười giá trị phân biệt, nhưng một số khóa xuất hiện hai lần.
- P9 vẫn xuất hiện một lần mỗi fact với text thiếu.

Đây là phép ghép sai dựng riêng cho bài, không phải khẳng định analytic model SAP luôn nhân dòng khi có hai text. Khi thử thật, dùng đúng truy vấn/drill-down của consumer và ghi semantics association; so trước/sau chính bước đang điều tra.

Cách chấp nhận không phải SUM(DISTINCT NET). L01 và một giao dịch khác có thể cùng số tiền hợp lệ; giá trị tiền không phải khóa. Phải sửa điều kiện/hợp đồng text và kiểm lại số lần xuất hiện của từng fact.

### 6.3. Dòng 0 mất mà tiền không đổi

Nếu một consumer loại L04, U_A còn 5 dòng/4 chứng từ thay vì 6/5, nhưng EUR vẫn 1500. Nếu người kiểm chỉ thử MARGIN hay tổng có dấu thì ca vẫn “đẹp”.

Điều kiện giữ khóa phải được chốt trước khi nhìn kết quả. Không hạ ngưỡng độ phủ vì “dòng đó không có doanh thu”. Bản đối soát AUDIT cần thấy cả chứng từ 0 theo hợp đồng này.

### 6.4. Hai sai lệch bù nhau

Biến thể riêng thay L02 từ 250 thành 240 EUR và L06 từ 350 thành 360 EUR, COST giữ nguyên:

- NET tổng EUR vẫn 2200 cho U_AB.
- Tập khóa không đổi, số dòng không đổi.
- Tổng signed delta NET = 0.
- Tổng trị tuyệt đối delta NET = 20 EUR.
- Hai giá trị dòng và margin của chúng sai so với S1.

Đó là lý do hồ sơ cần so theo khóa, không chỉ số nhóm. Delta chỉ có ý nghĩa sau khi hai phía duy nhất theo khóa và cùng currency. Với khóa trùng, phải báo DUPLICATE_KEY trước, không gom tổng nhóm rồi gọi đó là delta của một dòng.

### 6.5. Đổi loại tiền hoặc đưa người dùng vào sai ngữ cảnh

Nếu L05 bị gán nhầm EUR, U_AB trở thành EUR 2280 / USD 40. Tổng số “2320” không đổi nếu ai đó cộng sai chéo đơn vị. Kiểm schema phải đi cùng kiểm currency theo khóa.

Nếu U_A đọc cả tập U_AB, EUR là 2200 thay vì 1500, USD là 120 thay vì 80. Nhưng chỉ một tổng lớn hơn chưa đủ xác định lỗi nằm ở DAC, kết nối hay consumer. Hồ sơ phải ghi danh tính hiệu lực và đường đã được duyệt. Gặp dữ liệu quá phạm vi trong thực tế thì dừng đọc thêm, giữ bằng chứng tối thiểu và chuyển đúng đầu mối; không tự thử các lối khác.

## 7. Oracle tham chiếu: đồ thị và số liệu trong bộ nhớ

Mã JavaScript dưới đây không gọi mạng, không đọc file, không có SAP SDK và không thay đổi tenant. Có thể chạy bằng Node trong môi trường thực hành độc lập. Đây là **mô hình hợp đồng của bài**, không phải chương trình triển khai hoặc bộ phân tích dependency chuẩn của SAP.

Mã kiểm bốn điều: tìm prerequisite theo danh sách tự khai; nhận diện thay đổi ngoài C09; tính oracle chứng từ; bác bỏ các biến thể tổng khớp giả. Số tiền chuyển sang cent nguyên trước tính. Với dữ liệu thật lớn hơn, phải đánh giá miền số hoặc dùng cơ chế thập phân thích hợp, không sao chép giới hạn Number một cách máy móc.

```javascript
"use strict";
const rows = [
  ["L01","A100",2026,"011","POSTED","D100","10","P1","EUR",1000,600],
  ["L02","A100",2026,"011","POSTED","D100","20","P2","EUR",250,150],
  ["L03","A100",2026,"011","POSTED","D101","10","P1","EUR",-100,-60],
  ["L04","A100",2026,"011","POSTED","D102","10","P9","EUR",0,0],
  ["L05","A100",2026,"011","POSTED","D103","10","P2","USD",80,50],
  ["L06","A100",2026,"011","POSTED","D104","10","P1","EUR",350,210],
  ["L07","B200",2026,"011","POSTED","E100","10","P1","EUR",600,360],
  ["L08","B200",2026,"011","POSTED","E101","10","P2","EUR",-50,-30],
  ["L09","B200",2026,"011","POSTED","E102","10","P3","USD",40,25],
  ["L10","B200",2026,"011","POSTED","E103","10","P9","EUR",150,90],
  ["L11","C300",2026,"011","POSTED","X100","10","P1","EUR",900,540],
  ["L12","A100",2025,"011","POSTED","Y100","10","P1","EUR",700,420],
  ["L13","A100",2026,"011","DRAFT","Z100","10","P2","EUR",999,600],
  ["L14","A100",2026,"012","POSTED","N100","10","P3","EUR",100,60]
].map(([id,company,fy,period,state,doc,item,product,currency,net,cost]) =>
  ({id,source:"SYN",client:"100",ledger:"0L",company,fy,period,state,
    doc,item,product,currency,net:net*100,cost:cost*100}));
const scope = persona => {
  const companies = {U_A:["A100"],U_AB:["A100","B200"]}[persona];
  if (!companies) throw Error("UNKNOWN_PERSONA");
  return rows.filter(r => companies.includes(r.company) &&
    r.fy === 2026 && r.period === "011" && r.state === "POSTED");
};
const key = r => JSON.stringify(
  [r.source,r.client,r.ledger,r.company,r.fy,r.doc,r.item]);
const docKey = r => JSON.stringify(
  [r.source,r.client,r.ledger,r.company,r.fy,r.doc]);
function index(rs) {
  const m = new Map();
  for (const r of rs) {
    const required = [r.source,r.client,r.ledger,r.company,r.fy,r.doc,r.item];
    if (required.some(x => x === null || x === undefined || x === ""))
      throw Error("INVALID_KEY");
    if (m.has(key(r))) throw Error("DUPLICATE_KEY");
    m.set(key(r), r);
  }
  return m;
}
function totals(rs) {
  index(rs);
  const out = {};
  for (const r of rs) {
    if (!Number.isSafeInteger(r.net) || !Number.isSafeInteger(r.cost))
      throw Error("MISSING_OR_INVALID_MONEY");
    const g = out[r.currency] ??= {
      rows:0,docs:new Set(),net:0,cost:0,positive:0,negative:0,abs:0
    };
    g.rows++; g.docs.add(docKey(r));
    g.net += r.net; g.cost += r.cost;
    g.positive += Math.max(0,r.net);
    g.negative += Math.min(0,r.net); g.abs += Math.abs(r.net);
  }
  return Object.fromEntries(Object.entries(out).map(([c,g]) => [c,{
    rows:g.rows,docs:g.docs.size,net:g.net,cost:g.cost,
    margin:g.net-g.cost,positive:g.positive,negative:g.negative,abs:g.abs
  }]));
}
function compare(expected, observed) {
  const a=index(expected), b=index(observed);
  const missing=[...a.keys()].filter(k=>!b.has(k));
  const extra=[...b.keys()].filter(k=>!a.has(k));
  const changed=[];
  const deltaByCurrency={};
  for (const [k,x] of a) {
    if (!b.has(k)) continue;
    const y=b.get(k);
    if (x.currency !== y.currency || x.period !== y.period ||
        x.state !== y.state || x.product !== y.product) {
      changed.push({id:x.id,kind:"ATTRIBUTE"});
      continue; // Không tính delta chéo currency.
    }
    if (![x.net,x.cost,y.net,y.cost].every(Number.isSafeInteger))
      throw Error("MISSING_OR_INVALID_MONEY");
    if (x.net !== y.net || x.cost !== y.cost)
      changed.push({id:x.id,kind:"MONEY"});
    const delta=deltaByCurrency[x.currency] ??= {signedDelta:0,absDelta:0};
    delta.signedDelta += y.net-x.net;
    delta.absDelta += Math.abs(y.net-x.net);
  }
  return {missing:missing.length,extra:extra.length,
    changed,deltaByCurrency,
    pass:missing.length===0 && extra.length===0 && changed.length===0};
}
const H1={P1:"HARDWARE",P2:"HARDWARE",P3:"SERVICE",P9:"UNASSIGNED"};
const H2={...H1,P2:"SERVICE"};
function byClass(rs,h) {
  const out={};
  for (const r of rs) {
    const k=JSON.stringify([h[r.product] ?? "UNASSIGNED",r.currency]);
    out[k]=(out[k] ?? 0)+r.net;
  }
  return out;
}
const texts=[
  ["P1","vi","Máy bơm"],["P1","en","Pump"],
  ["P2","vi","Van"],["P2","en","Valve"],["P3","vi","Dịch vụ"]
];
function textJoin(rs,langRequired) {
  return rs.flatMap(r => {
    const ts=texts.filter(t=>t[0]===r.product &&
      (!langRequired || t[1]==="vi"));
    return (ts.length ? ts : [[r.product,"vi",null]])
      .map(t=>({...r,text:t[2]}));
  });
}
// Chỉ để quan sát fan-out trước khi cổng unique key từ chối.
function rawMoney(rs) {
  return rs.reduce((a,r)=>(a[r.currency]=(a[r.currency]??0)+r.net,a),{});
}
const deps={
  STG_DOC:[], V_DOC_NORM:["STG_DOC"],
  TEXT_PRODUCT:[], HIER_PRODUCT:[],
  DIM_PRODUCT:["TEXT_PRODUCT","HIER_PRODUCT"],
  V_PERM_COMPANY:[], DAC_COMPANY:["V_PERM_COMPANY"],
  F_DOC_SEC:["V_DOC_NORM","DAC_COMPANY"],
  AM_DOC_CTRL:["F_DOC_SEC","DIM_PRODUCT"],
  V_DOC_AUDIT:["F_DOC_SEC"]
};
function prerequisites(target) {
  const result=[],active=new Set(),done=new Set();
  function walk(n) {
    if (!(n in deps)) throw Error("UNKNOWN_DEPENDENCY:"+n);
    if (active.has(n)) throw Error("CYCLE:"+n);
    if (done.has(n)) return;
    active.add(n);
    for (const p of deps[n]) walk(p);
    active.delete(n); done.add(n); result.push(n);
  }
  walk(target); return result;
}
function impacts(seed) {
  const seen=new Set(),todo=[seed];
  while(todo.length) {
    const n=todo.shift();
    for(const [consumer,inputs] of Object.entries(deps)) {
      if(inputs.includes(n) && !seen.has(consumer)) {
        seen.add(consumer);todo.push(consumer);
      }
    }
  }
  return [...seen].sort();
}
const pending=["V_DOC_NORM","F_DOC_SEC","AM_DOC_CTRL","HIER_PRODUCT"];
const approved=new Set(["V_DOC_NORM","F_DOC_SEC","AM_DOC_CTRL"]);
const closure=prerequisites("AM_DOC_CTRL");
const outside=closure.filter(n=>pending.includes(n)&&!approved.has(n));
const a=scope("U_A"), ab=scope("U_AB");
const clone=rs=>rs.map(r=>({...r}));
const eq=(x,y,label)=>{if(JSON.stringify(x)!==JSON.stringify(y))throw Error(label);};
eq([a.length,new Set(a.map(docKey)).size],[6,5],"U_A_KEYS");
eq([ab.length,new Set(ab.map(docKey)).size],[10,9],"U_AB_KEYS");
eq([totals(a).EUR.net,totals(a).USD.net],[150000,8000],"U_A_NET");
eq([totals(ab).EUR.net,totals(ab).EUR.cost,totals(ab).EUR.margin],
  [220000,132000,88000],"U_AB_EUR");
eq([totals(ab).USD.net,totals(ab).USD.cost],[12000,7500],"U_AB_USD");
eq([totals(ab).EUR.positive,totals(ab).EUR.negative,totals(ab).EUR.abs],
  [235000,-15000,250000],"SIGNED_CHECKS");
eq(outside,["HIER_PRODUCT"],"OUTSIDE_C09");
eq(closure.length,9,"CLOSURE");
eq(impacts("F_DOC_SEC"),["AM_DOC_CTRL","V_DOC_AUDIT"],"IMPACTS");
eq(compare(ab,clone(ab)).pass,true,"UNCHANGED");
const noZero=ab.filter(r=>r.id!=="L04");
eq([noZero.length,totals(noZero).EUR.net],[9,220000],"LOST_ZERO_TOTAL");
eq(compare(ab,noZero).missing,1,"LOST_ZERO_KEY");
const offset=clone(ab);
offset.find(r=>r.id==="L02").net-=1000;
offset.find(r=>r.id==="L06").net+=1000;
eq(compare(ab,offset).deltaByCurrency.EUR,
  {signedDelta:0,absDelta:2000},"OFFSET_EUR");
const crossCurrency=clone(ab);
crossCurrency.find(r=>r.id==="L02").net-=1000;
crossCurrency.find(r=>r.id==="L05").net+=1000;
const crossCheck=compare(ab,crossCurrency);
eq(crossCheck.pass,false,"CROSS_CURRENCY_FAIL");
eq(crossCheck.deltaByCurrency.EUR,
  {signedDelta:-1000,absDelta:1000},"EUR_DELTA_SEPARATE");
eq(crossCheck.deltaByCurrency.USD,
  {signedDelta:1000,absDelta:1000},"USD_DELTA_SEPARATE");
const badCurrency=clone(ab);
badCurrency.find(r=>r.id==="L05").currency="EUR";
eq(compare(ab,badCurrency).pass,false,"CURRENCY");
eq([textJoin(a,false).length,textJoin(ab,false).length],[11,17],"FANOUT_ROWS");
eq(rawMoney(textJoin(ab,false)),{EUR:425000,USD:20000},"FANOUT_MONEY");
eq(textJoin(ab,true).length,10,"TEXT_OK");
const h1=byClass(ab,H1),h2=byClass(ab,H2);
eq([h1['["HARDWARE","EUR"]'],h2['["HARDWARE","EUR"]'],
    h2['["SERVICE","EUR"]']],[205000,185000,20000],"HIER_SHIFT");
let duplicateBlocked=false;
try { totals([...ab,{...ab[0]}]); }
catch(e) { duplicateBlocked=e.message==="DUPLICATE_KEY"; }
eq(duplicateBlocked,true,"DUPLICATE");
let nullBlocked=false;
try { totals(ab.map(r=>r.id==="L02"?{...r,net:null}:r)); }
catch(e) { nullBlocked=e.message==="MISSING_OR_INVALID_MONEY"; }
eq(nullBlocked,true,"NULL");
eq(compare(a,ab).extra,4,"WRONG_SCOPE");
console.log("DEP-09 fixture and review-model checks PASS");
console.log({closure,outside,impacted:impacts("F_DOC_SEC"),
  U_A:totals(a),U_AB:totals(ab),H1:h1,H2:h2});
```

`compare` trả `deltaByCurrency`, mỗi đồng tiền có signed delta và abs delta riêng, theo cent của đồng tiền đó. Ca bù trừ L02/L06 cho EUR = 0/2000 cent; ca riêng L02 giảm 10 EUR và L05 tăng 10 USD phải giữ EUR = -1000/1000, USD = +1000/1000, không gộp thành delta 0. Khóa trùng vẫn bị từ chối trước, còn thuộc tính currency khác nhau làm thất bại phép so mà không trừ tiền chéo đơn vị.

**Giới hạn của oracle:** nó không đọc trạng thái SAP, không phát hiện một dependency chưa khai báo, không xác nhận role, không thử cú pháp mô hình và không đo thời gian deploy. Kết quả PASS chỉ xác nhận các phép tính và quy tắc học tập trong đoạn mã. Một danh sách dependency sai nhưng tự nhất quán vẫn có thể qua chương trình; vì vậy đối chiếu với định nghĩa, công cụ và chủ sở hữu là cửa riêng.

Hàm prerequisites trả thứ tự phù hợp cho **đồ thị giả lập có hướng không chu trình**. Nó không bảo đảm rằng một thứ tự thủ công là cách triển khai được hỗ trợ cho mọi loại object SAP. Đừng dùng mảng output làm lệnh triển khai. Bài chỉ dùng nó để tìm object bị bỏ quên.

## 8. Quy trình preflight trên một hồ sơ được phép

### 8.1. Cổng A: định danh và trạng thái

Trước mỗi lượt, ghi tenant/môi trường, space, tên kỹ thuật, loại object, contract version, người chuẩn bị và thời điểm kiểm. Caption giống nhau giữa DEV và QA không chứng minh đang xem đúng đích.

Đối chiếu định nghĩa được đề nghị với manifest:

1. Đúng object và đúng nội dung C09.
2. Không có bản sửa ngoài phạm vi trong các nguồn liên quan.
3. Phần không đổi có bằng chứng còn khớp bản được chấp nhận.
4. Thông báo validation và trạng thái được lưu đủ để người duyệt đọc lại.
5. Không có cập nhật mới làm hồ sơ cũ hết hiệu lực.

Theo [Validating Objects](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/685b1e0785ba430ba3d64702cd4dc1b0.html), severity Info, Warning và Error có ý nghĩa khác nhau. Warning không tự chặn sản phẩm thao tác, nhưng trong hồ sơ này một tác động chưa có chủ xử lý vẫn là lý do **chưa chấp nhận nghiệp vụ**. Khả năng bấm tiếp không phải phê duyệt rủi ro.

### 8.2. Cổng B: schema và ngữ nghĩa

Lập diff theo cột, không chỉ theo số lượng cột:

| Nội dung | Kỳ vọng C09 | Bằng chứng để từ chối nếu khác |
|---|---|---|
| Khóa dòng | Không đổi thành phần hoặc ngữ nghĩa | Thiếu client/company/item, khóa trùng |
| NET | Giữ số có dấu và currency | Thành text, đổi scale không chủ ý, NULL bị đổi 0 |
| COST | Có cùng grain/đơn vị với NET | Join thêm chi phí nhiều dòng rồi nhân NET |
| MARGIN | NET − COST cùng currency | Trừ số tiền khác đơn vị hoặc tính trên nhóm sai |
| QUALITY_FLAG | Phản ánh đầy đủ, không thay tiền | Flag “đạt” khi amount chưa biết |
| Chiều | H1/T1 giữ nguyên | H2 đi cùng hoặc text đổi ngôn ngữ |
| Tham số và filter | Giữ hợp đồng FY/period/state | Default mới làm đổi tập chọn |
| Quyền | Chính sách U_A/U_AB không đổi | Danh tính khác hoặc object chưa bảo vệ |

[Modifying Objects That Have Dependent Objects](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/modifying-objects-that-have-dependent-objects-f315863.md) nêu tác động của xóa/đổi kiểu cột và thay input parameter lên consumer. Bổ sung cột cũng không làm nó tự xuất hiện trong mọi output phía sau. Vì vậy hồ sơ phải chỉ ra consumer nào cần điều chỉnh và consumer nào phải giữ tương thích.

Với view sử dụng Release State, kiểm hợp đồng ổn định theo [Releasing Stable Views for Consumption](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/releasing-stable-views-for-consumption-5b99e9b.md). Không đổi nhầm trạng thái phát hành để loại một cảnh báo. Nếu cần thay đổi phá vỡ hợp đồng cũ, lập hướng successor và di chuyển consumer được duyệt, không gọi thao tác đó là “vá nhỏ C09”.

### 8.3. Cổng C: các dependency ngoài schema

Cần ghi ít nhất các nhóm sau cho DEP-09:

- **Dữ liệu nguồn:** S1 đã chốt; nguồn chưa chuyển sang một batch khác trong lúc so.
- **Text/hierarchy:** T1/H1 được xác nhận; có ngoại lệ P9.
- **Policy:** danh tính hiệu lực và danh sách công ty của từng persona giữ nguyên.
- **Cross-space:** đối tượng share đúng nguồn, tên kỹ thuật và hợp đồng; phạm vi không xem được có người xác nhận.
- **Dữ liệu đã lưu:** nếu consumer dùng bản lưu thì ghi riêng mốc của bản đó, không suy từ deploy metadata.
- **Lịch và tải:** cửa sổ thử không chồng một lượt nạp hoặc thay đổi chung chưa kết thúc; ngưỡng là chính sách dự án.
- **Consumer ngoài graph:** có người chịu trách nhiệm thử lại NET trong workbook/SAC và bản audit.

Không yêu cầu quyền rộng hơn chỉ để sơ đồ “hết khóa”. Có thể dùng xác nhận về dependency, phiên bản và trạng thái của chủ object mà không đọc dữ liệu nhạy cảm của object đó. Nếu bằng chứng đó chưa đến, để cổng tương ứng chưa đạt.

### 8.4. Cổng D: dữ liệu và quyền ở đường tiêu thụ

Chuẩn bị hai bộ expected riêng cho U_A và U_AB. Sau một lượt runtime được phép, expected được so với observed của **chính đường đọc đó**, không lọc từ đầu ra tài khoản rộng rồi gọi là kiểm quyền hẹp.

Thứ tự kiểm:

1. Cùng snapshot, filter, object version và persona.
2. Schema/kiểu/đơn vị phù hợp.
3. Khóa bắt buộc, không NULL và không trùng.
4. Tập khóa thiếu/thừa theo hai chiều.
5. Currency, product, kỳ và trạng thái theo từng khóa.
6. NET/COST/MARGIN theo khóa.
7. Nhóm tiền, chứng từ, chiều H1/T1 và tổng có dấu.
8. Cờ chất lượng, dòng 0, ngoại lệ text và mẫu không có dòng.
9. Lượt trên consumer cũ và mới, không chỉ preview của modeler.

Nếu nguồn hoặc consumer chỉ cho phép kiểm tổng hợp, ghi grain được cam kết và hạ mức kết luận. Không bịa chi tiết để lấp bảng. Muốn nghiệm thu từng dòng phải có bằng chứng chi tiết được phép.

## 9. Trình tự thử, điều kiện dừng và phương án trở lại

### 9.1. Lịch minh họa có cổng, không phải script chạy

| Mốc giả lập UTC+07 | Điều kiện cần trước bước | Hành động thuộc kế hoạch được duyệt riêng | Nếu chưa đạt |
|---|---|---|---|
| 19:50 | Danh sách nguồn/consumer đủ người phụ trách | Chốt manifest, S1/T1/H1 và baseline | Chưa mở cửa thử |
| 20:00 | Không còn HIER-H2 ngoài C09 trong phạm vi hiệu lực | Rà lại closure, validation, diff và phê duyệt | Hoãn, không bấm thử để dò |
| 20:05 | Quyền thao tác/runtime/tài nguyên đã xác nhận | Người được ủy quyền thực hiện gói theo cơ chế hỗ trợ | Ghi trạng thái thật, không suy tất cả đã xong |
| 20:15 | Đối tượng cần dùng có trạng thái phù hợp | Kiểm smoke schema/khóa/số trên mẫu được phép | Giữ cổng tiêu thụ, phân loại lỗi |
| 20:20 | Smoke hợp lệ | Hồi quy U_A/U_AB, H1/T1, AUDIT và consumer cũ | Không công bố kết luận toàn gói |
| 20:30 | Đủ bằng chứng và ngoại lệ được chấp nhận | Quyết định chấp nhận hoặc trở lại theo kế hoạch | Chuyển điều phối, không kéo dài tùy tiện |

Không có cam kết bước nào chỉ mất năm phút. Các mốc là lịch học tập để nhấn mạnh dependency giữa quyết định; thời lượng thật cần đo trên môi trường phù hợp và phải có người chịu trách nhiệm.

Một lượt deploy không thay thế nạp dữ liệu hoặc làm mới consumer. Nếu AM nhìn dữ liệu khác AUDIT vì hai snapshot, trước tiên phân loại đó là **khác ngữ cảnh**, chưa kết luận công thức sai hay nguồn mất dòng.

### 9.2. Khi chỉ một phần gói hoàn tất

Ví dụ quan sát giả lập: NORM-C09 và FACT-C09 đã hiện ở runtime, AM-C09 báo lỗi. Không ghi “gói rollback tự động” nếu chưa có bằng chứng. Chụp lại trạng thái từng object, definition ID, thông báo liên quan và consumer đang dùng gì.

Kế hoạch DEP-09 yêu cầu:

- Chưa cho bộ báo cáo mới sử dụng COST/MARGIN như sản phẩm đã nghiệm thu.
- Thử NET của consumer cũ trên nguồn hiện tại theo cổng tương thích đã định.
- Xác định lỗi thuộc definition, dependency, quyền hay runtime; không sửa ba thứ cùng lúc rồi mất dấu nguyên nhân.
- Người điều phối chọn phương án sửa tiếp hoặc trở lại bộ B0; mỗi phương án có phê duyệt và phép kiểm riêng.
- Không xóa bảng, dữ liệu hay bản sửa ngoài C09 để ép môi trường trở về trạng thái mong muốn.

Đây là yêu cầu quản lý của tình huống, không phải tuyên bố SAP đảm bảo một giao dịch triển khai nguyên khối qua nhiều space.

### 9.3. Rollback định nghĩa không phải phục hồi mọi dữ liệu

[Reviewing and Restoring Object Versions](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/reviewing-and-restoring-object-versions-4f717cc.md) cho biết khả năng xem/restore khác nhau theo loại object, và bản được khôi phục vẫn phải qua validation cùng bước hoàn tất phù hợp. Không dùng một chức năng restore để hứa phục hồi dữ liệu đã mất, quyền, lịch hoặc cache của consumer.

Trong DEP-09, phương án trở lại phải trả lời:

| Thành phần | Trạng thái cần tái lập hoặc xác nhận |
|---|---|
| NORM / FACT / AM | Bộ định nghĩa B0 tương thích, theo khả năng hỗ trợ và phê duyệt |
| HIER / TEXT / policy | Vẫn H1/T1/P1; không trộn thay đổi ngoài C09 |
| Dữ liệu | S1 còn được phép dùng để so; nếu nguồn đã tiến mốc thì cần oracle của mốc mới |
| Quyền | U_A/U_AB không bị đổi bởi cách xử lý sự cố |
| AUDIT / consumer | Đọc đúng object, đúng snapshot; không chỉ hiện cache cũ |
| Bằng chứng | Lịch sử C09 và lỗi giữ nguyên, ghi ai quyết định và phép kiểm sau trở lại |

Điều kiện chứng minh trở lại không chỉ là icon xanh. Chạy lại tập khóa, currency, số dòng, tiền theo khóa và drill-down H1 cho cả persona. Nếu chưa làm được, ghi “đã thực hiện bước khôi phục định nghĩa, **chưa xác nhận sản phẩm trở lại trạng thái chấp nhận**”.

### 9.4. Khi có vận chuyển nội dung giữa môi trường

[Transporting Content Between Tenants](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/df12666cf98e41248ef2251c564b0166.html?locale=en-US) và [Exporting Content for Sharing with Other Tenants](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/44e775c3b7d24d2483caaf02c598bc21.html?locale=en-US) mô tả các điều kiện vận chuyển theo loại nội dung. Bài không giả định một gói chứa toàn bộ dữ liệu hoặc cấu hình môi trường.

Nếu C09 chuyển DEV → QA, cần thêm manifest mapping và prerequisite đích: space/object/source connection được tham chiếu, policy đã được phê duyệt, dữ liệu kiểm thử và nơi lưu bằng chứng. “Gói đã đến” không chứng minh nguồn QA đúng S1 hoặc identity tương đương DEV. Không chép thông tin xác thực trong file định nghĩa hay biên bản.

## 10. Ma trận ca kiểm trước khi chấp nhận gói

| Ca độc lập | Đầu vào hoặc quan sát | Kỳ vọng của DEP-09 |
|---|---|---|
| DP-01 | NORM/FACT/AM đúng C09, H1/T1/P1 giữ nguyên | Qua review định nghĩa; runtime vẫn cần bằng chứng riêng |
| DP-02 | HIER-H2 đang chờ, chưa được duyệt | Giữ cổng trước triển khai; không coi là thay đổi phụ vô hại |
| DP-03 | Chỉ xem Data Analysis nên thiếu DAC/association trong hồ sơ | Chưa đủ dependency review |
| DP-04 | Có Unauthorized trên nhánh liên quan | Ghi giới hạn, xin xác nhận đúng đầu mối; không dò quyền |
| DP-05 | Xóa NET cũ, thêm NET_NEW cùng kiểu | Phá hợp đồng cũ; chưa được nhận như C09 tương thích |
| DP-06 | Schema đúng nhưng U_A có đủ 10 dòng U_AB | Không đạt phạm vi; dừng đọc thêm trong thực tế |
| DP-07 | U_A mất L04 | Không đạt dù EUR vẫn 1500 |
| DP-08 | L02 giảm 10, L06 tăng 10 | Không đạt: hai khóa sai, abs delta NET 20 |
| DP-09 | U_AB/EUR 2200 nhưng drill-down H2 | Không đạt hợp đồng giữ H1 |
| DP-10 | Query text bỏ LANG | Không đạt: U_AB 17 dòng, EUR 4250/USD 200 |
| DP-11 | L05 chuyển EUR | Không đạt thuộc tính; không tính delta chéo tiền |
| DP-12 | Một khóa xuất hiện hai lần | Báo trùng trước so delta dòng |
| DP-13 | L02 NET NULL, cổng hiển thị đủ | Không đạt chất lượng; không thay 0 hoặc nhận tổng phần biết |
| DP-14 | AM runtime lỗi, NORM/FACT đã thay đổi | Gói chưa hoàn tất; kiểm từng trạng thái, kích hoạt điều phối |
| DP-15 | Khôi phục định nghĩa nhưng workbook chưa xác nhận refresh/mốc | Chưa chứng minh trở lại hợp đồng |
| DP-16 | Preview modeler khớp, chưa có lượt U_A/U_AB | Chưa nghiệm thu đường người dùng |
| DP-17 | AUDIT không thuộc gói sửa nên bị bỏ kiểm | Không đủ hồi quy nguồn chung |
| DP-18 | Snapshot đổi sau baseline | Lập lại so sánh cùng mốc; không dùng dung sai che khác mốc |

Bốn tiêu chí đầu-cuối để người duyệt có thể bác bỏ một kết luận dễ dãi:

1. **Đúng phạm vi định nghĩa:** chỉ bộ C09 đã duyệt được xem xét; thay đổi H2 chưa duyệt làm dừng trước bước tác động runtime.
2. **Giữ dữ liệu và ngữ nghĩa:** cùng S1/T1/H1, U_A đúng sáu dòng/năm chứng từ, U_AB đúng mười/chín; từng currency và phân loại khớp các bảng chuẩn.
3. **Giữ đường truy cập:** identity cùng phạm vi được xác nhận, không dùng kết quả tài khoản rộng thay cho persona hẹp.
4. **Có bằng chứng kết thúc:** trạng thái từng object, phép hồi quy và phương án xử lý lỗi được ghi; phần chưa chạy không mang nhãn runtime PASS.

Các tiêu chí trên là hợp đồng học tập. Không áp một con số dung sai tiền hoặc một thời lượng cửa sổ của case thành mặc định cho mọi dữ liệu SAP.

## 11. Hồ sơ kết luận đã điền

```text
Hồ sơ: DEP-09
Môi trường mô tả: LAB-QA, hoàn toàn giả lập
Yêu cầu: bổ sung cờ chất lượng và COST/MARGIN, giữ NET/khóa/quyền
Bộ dữ kiện: S1 + TEXT-T1 + HIER-H1 + PERM-P1

Kết quả review ban đầu:
- Có NORM-C09, FACT-C09, AM-C09 đúng phạm vi đề nghị.
- Có HIER-H2 ngoài C09 chưa duyệt, chuyển P2 sang SERVICE.
- Gói như đang đứng: CHƯA CHẤP NHẬN ĐỂ TRIỂN KHAI.
- Chủ master xử lý HIER và cung cấp xác nhận trạng thái; cần rà lại manifest.

Bằng chứng tính toán fixture:
- U_A 6 dòng/5 chứng từ; EUR 1500/900/600; USD 80/50/30.
- U_AB 10 dòng/9 chứng từ; EUR 2200/1320/880; USD 120/75/45.
- H2 giữ tổng tiền nhưng chuyển EUR 200 và USD 80 giữa phân loại.
- Ca mất dòng 0 và bù trừ bị từ chối bằng khóa/delta.
- Oracle trong bài không thực thi deploy hoặc kiểm SAP runtime.

Điều kiện thử tiếp:
- H1/T1/P1 và các definition ID trong manifest được xác nhận lại.
- Không còn thay đổi ngoài phạm vi; đủ owner cho AUDIT và consumer.
- Lượt sandbox, identity, cơ chế triển khai và cửa sổ đã được duyệt riêng.
- Kế hoạch trở lại và phép kiểm sau lỗi có người chịu trách nhiệm.

Phần chưa xác minh:
- Trạng thái/định nghĩa thật của tenant, dữ liệu thật, role thật.
- Cơ chế triển khai, thời lượng, tài nguyên, consumer runtime.
- Không có bằng chứng cho phép ghi gói đã deploy hoặc nghiệm thu SAP.
```

Ba quyết định thiết kế cần giải thích:

- **Tách prerequisite khỏi consumer bị tác động:** nhờ vậy HIER không bị bỏ sót ở đầu vào, AUDIT không bị bỏ sót ở đầu ra. Cùng một danh sách object không đủ diễn đạt hai trách nhiệm.
- **Giữ oracle S1 độc lập với output đang kiểm:** các ca H2, mất dòng 0 và bù trừ có thể làm tổng khớp. Bằng chứng theo khóa/chiều ngăn việc dùng chính lỗi làm chuẩn.
- **Chốt cổng trước hành động và cổng sau quan sát:** review định nghĩa đạt chỉ cho phép đề nghị lượt thử; nghiệm thu cần kết quả thật đúng ngữ cảnh. Hai trạng thái không được nhập chung.

### 11.1. Sản phẩm đầu-cuối và điều kiện chấp nhận

Gói bàn giao DEP-09 gồm graph mục 3, manifest mục 4, bộ S1/T1/H1/P1 và bảng chuẩn mục 5, oracle mục 7, bốn cổng mục 8, kế hoạch lỗi một phần/trở lại mục 9 và hồ sơ kết luận đã điền ở trên. Người duyệt nhận được cả quyết định **chưa chấp nhận gói ban đầu** lẫn điều kiện mở lại review, không phải một mẫu trống hoặc cam kết đã thực thi trên SAP. Ba quyết định thiết kế vừa nêu giải thích vì sao từng thành phần phải đi cùng nhau.

| Đầu vào đã chốt (Given) | Phép kiểm (When) | Đầu ra và quyết định bắt buộc (Then) |
|---|---|---|
| Manifest ban đầu có NORM/FACT/AM thuộc C09 và HIER-H2 chưa duyệt | So ba tập đối tượng, trạng thái và diff trước cửa runtime | Giữ cổng chưa chấp nhận triển khai; ghi HIER_PRODUCT, chủ master và việc xác nhận lại H1. Không tự ghi đè H2 hoặc thử deploy để dò tác động |
| Bộ C09 hợp lệ với S1/T1/H1/P1, cùng hai persona đã được xác nhận | Đối chiếu tập khóa, tiền từng khóa và drill-down với oracle | U_A 6 dòng/5 chứng từ, EUR 1500/900/600 và USD 80/50/30; U_AB 10/9, EUR 2200/1320/880 và USD 120/75/45. Các giá trị là NET/COST/MARGIN; chỉ ghi runtime đạt khi đã có observed thật |
| Ca độc lập thay H1 bằng H2 hoặc bù L02/L06, các yếu tố khác giữ gốc | So phân loại và delta theo từng currency, không chỉ grand total | Từ chối H2 do chuyển 200 EUR và 80 USD ngoài C09; từ chối bù trừ do abs delta EUR 20 dù signed delta EUR bằng 0 |
| NORM/FACT đã đổi, AM lỗi; sau đó có đề nghị trở lại B0 | Rà từng trạng thái và kiểm bộ tương thích, mốc dữ liệu, persona, AUDIT và consumer | Gói vẫn chưa hoàn tất cho tới khi đủ bằng chứng sau xử lý; restore định nghĩa hay workbook còn số cũ không được dùng thay xác nhận phục hồi sản phẩm |

Mỗi hàng là ca riêng, không cộng dồn biến thể. Số học fixture có thể tái lập cục bộ; identity, trạng thái tenant và kết quả runtime là những cửa còn phải xác minh trong lượt riêng được phép.

Ngoại lệ P9 thiếu text và ở UNASSIGNED còn mở. Nếu nghiệp vụ cho phép nhóm chưa phân loại, có thể tiếp tục kiểm tiền với ngoại lệ đó được ghi rõ. Nếu yêu cầu mọi dòng phải có tên/nhánh, sản phẩm chưa đạt độ đầy đủ dù tiền đúng. Không tự điền một tên hay nhánh để hoàn thành hồ sơ.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Chỉ ghi tên AM được chọn | Không rà nguồn đang chờ; HIER-H2 ngoài C09 có thể bị bỏ sót trong review | Chốt manifest, trạng thái và diff của từng prerequisite; giữ cổng khi H2 chưa có quyết định |
| Xem graph chỉ theo luồng dữ liệu | Quan hệ association/DAC không nằm hết trong Data Analysis, làm thiếu đầu mối kiểm quyền/ngữ nghĩa | Rà Dependency Analysis cùng sổ hợp đồng; ghi loại cạnh và chủ xác nhận |
| Có Unauthorized thì ghi không có dependency | Nhầm giới hạn quyền quan sát với không tồn tại; hồ sơ tuyên bố đủ dù nhánh chưa rõ | Ghi chưa xác minh và nhờ chủ object xác nhận tối thiểu, không thử lối truy cập khác |
| “Warning không chặn nên được duyệt” | Khả năng thao tác bị lẫn với chấp nhận rủi ro; consumer có thể bị ảnh hưởng chưa xử lý | Giữ nguyên severity, bổ sung owner/quyết định cho từng tác động trước khi mở cổng |
| Thêm cột rồi coi mọi output đã có cột | Consumer có schema riêng; COST có thể chưa đi tới AM dù nguồn đã thêm | So schema từng điểm cần dùng COST/QUALITY_FLAG; thử NET cũ riêng với COST/MARGIN mới |
| HIER không đổi NET nên bỏ review | H2 giữ grand total nhưng chuyển 200 EUR và 80 USD giữa các phân loại | So H1/H2, membership và drill-down tại cùng snapshot; xử lý ngoài C09 với đúng chủ |
| Chỉ COUNT DISTINCT khóa | Khóa vẫn đủ nhưng tần suất không còn một; fan-out U_AB cho 17 dòng/4250 EUR/200 USD | Kiểm tần suất trước delta; chốt LANG và tính duy nhất text, không SUM DISTINCT tiền |
| Lọc dòng 0 để giảm mẫu thử | Mất L04/D102 vẫn giữ EUR 1500; kiểm tổng không thấy mất chứng từ | Giữ L04 trong expected và so khóa hai chiều, số dòng/chứng từ 6/5 của U_A |
| Cộng EUR với USD hoặc gộp delta chéo tiền | Đơn vị khác nhau bị bù trừ giả; -10 EUR và +10 USD không là delta 0 | Giữ currency theo khóa, tính deltaByCurrency và từ chối sai currency trước trừ tiền |
| Dùng modeler làm bằng chứng viewer | Preview có thể khác identity hoặc phạm vi, không chứng minh chính sách U_A | Mỗi đường persona có manifest và observed riêng; không lọc đầu ra rộng để giả lập quyền hẹp |
| Deploy xong thì bỏ AUDIT | FACT là nguồn chung; consumer NET cũ vẫn có thể hỏng dù không thuộc gói sửa | Hồi quy AUDIT, SAC/workbook theo hợp đồng và lấy xác nhận owner đúng đường đọc |
| Restore một view rồi gọi “toàn hệ đã hồi phục” | Định nghĩa, dữ liệu, quyền và cache có vòng đời khác; số cũ có thể chỉ từ cache | Kiểm bộ B0 tương thích, H1/T1/P1, mốc nguồn và observed của cả hai persona sau xử lý |
| Đổi nhiều thứ khi có lỗi | Không biết sai lệch do definition, dependency hay quyền, mất khả năng kiểm sau sửa | Ghi trạng thái từng object, chọn phương án được duyệt và so lại cùng bộ dữ kiện |
| Tự mở quyền để hoàn tất graph | Vượt phạm vi và làm ngữ cảnh thử thay đổi; tổng có thể giả đúng dưới tài khoản rộng | Dùng xác nhận tối thiểu của chủ phụ thuộc; giữ cổng chưa đạt khi bằng chứng chưa đủ |

## Bài thực hành

### Bài 1. Khoanh ba tập đối tượng

Từ manifest và graph, lập ba danh sách: thay đổi C09 được phép, prerequisite cần xác nhận và consumer phải hồi quy. Giải thích vì sao V_DOC_AUDIT không phải prerequisite của AM nhưng vẫn không được bỏ kiểm.

### Bài 2. Chặn thay đổi không liên quan

Người triển khai nói: “H2 chỉ đổi phân loại, NET vẫn 2200 EUR nên không cần trì hoãn C09”. Viết một kết luận bốn câu, có bằng chứng định lượng, phần chưa biết và bước tiếp theo; không yêu cầu ghi đè bản sửa của người khác.

### Bài 3. Đúng tổng nhưng sai hai dòng

Trong output U_AB, L02 = 240 EUR, L06 = 360 EUR; các giá trị còn lại giữ nguyên. Tính NET nhóm, signed delta, abs delta và quyết định. Nêu tại sao tổng COST và MARGIN toàn nhóm cũng không cứu được ca này.

### Bài 4. Một người không thấy đủ graph

Bạn có thể xem AM, F và DIM, nhưng một nhánh policy hiện Unauthorized. Một đồng nghiệp đề nghị tạm dùng tài khoản quản trị để xuất toàn bộ metadata và dữ liệu cho bạn. Hãy lập danh sách bằng chứng tối thiểu cần người có thẩm quyền xác nhận và hành động phải tránh.

### Bài 5. Gói hoàn tất một phần

Quan sát giả lập: NORM/FACT là C09, AM lỗi runtime, workbook còn hiện tổng cũ. Hãy viết trạng thái gói, ba câu hỏi cần làm rõ và tiêu chí kiểm sau một phương án trở lại B0. Không suy rằng dữ liệu đã mất hay cache cũ là bằng chứng rollback thành công.

### Bài 6. Tên cột giữ nguyên, loại tiền sai

Trong output, L05 chuyển từ USD sang EUR, NET vẫn 80. Tính EUR/USD của U_AB; chỉ ra phép kiểm nào phải chạy trước delta. Một tổng chéo tiền 2320 có giá trị gì trong nghiệm thu này?

### Bài 7. Phân biệt transport và dữ liệu

Một gói định nghĩa từ DEV đã import vào QA nhưng chưa xác nhận nguồn S1, mapping space và persona. Hãy viết kết luận cho phép/không cho phép nghiệm thu, phần cần kiểm tại QA và cách ghi phần chưa chạy.

<details>
<summary>Gợi ý lời giải và lập luận Bài 1–7</summary>

**Bài 1:** Thay đổi được phép là NORM, FACT và AM theo C09. Prerequisite review của AM gồm STG, NORM, PERM, DAC, FACT, TEXT, HIER, DIM và AM theo graph của case; nguồn không đổi vẫn phải có xác nhận trạng thái. Consumer bị tác động gồm AM, AUDIT và các đường nhận đã ghi. AUDIT dùng FACT nên chịu tác động khi FACT đổi; nó không cung cấp nguồn cho AM và không nằm trên đường prerequisite của AM.

**Bài 2:** Chưa chấp nhận triển khai C09 như manifest hiện tại vì có HIER-H2 ngoài phạm vi chưa duyệt. H2 giữ EUR 2200/USD 120 nhưng chuyển EUR 200 và USD 80 giữa HARDWARE và SERVICE. Chưa biết cơ chế runtime sẽ đưa những bản chờ nào đi cùng, nên không dùng tổng khớp làm phép thử an toàn. Chủ master xử lý thay đổi H2 theo quy trình rồi nhóm kiểm xác nhận lại manifest/closure và quyền thử.

**Bài 3:** NET EUR vẫn 2200; signed delta = -10 + 10 = 0; abs delta = 10 + 10 = 20 EUR. Hai dòng khác S1 nên không đạt hợp đồng chi tiết. COST nhóm vẫn 1320, MARGIN nhóm vẫn 880 vì tổng NET không đổi, nhưng margin của L02/L06 lần lượt giảm/tăng 10; tổng nhóm không chứng minh đúng từng dòng.

**Bài 4:** Cần xác nhận định danh policy/DAC, revision đang hiệu lực, nguồn gán, phạm vi U_A/U_AB và tác động C09 trong đúng kế hoạch. Chủ object có thể cung cấp xác nhận hoặc kết quả kiểm tối thiểu được duyệt, không cần gửi toàn bộ dữ liệu hay bí mật. Giữ nhánh chưa có bằng chứng ở trạng thái chưa xác minh; không đổi tài khoản, dò thêm đường, xin quyền rộng chỉ để làm sạch graph hoặc nhận bản xuất ngoài quyền.

**Bài 5:** Gói chưa hoàn tất, chưa nghiệm thu consumer mới. Cần biết: trạng thái chính xác từng definition/runtime; workbook đọc version/snapshot/identity nào và đã refresh thành công chưa; lỗi AM và phương án được điều phối duyệt là gì. Sau trở lại, xác nhận bộ B0 tương thích, H1/T1/P1, cùng mốc dữ liệu rồi kiểm lại U_A/U_AB, tập khóa, currency, số theo dòng, AUDIT và consumer. Workbook hiện số cũ chỉ là quan sát, không chứng minh một hành động khôi phục đã xong.

**Bài 6:** EUR = 2200 + 80 = 2280, USD = 120 - 80 = 40. Phải kiểm thuộc tính currency trên cùng khóa trước khi trừ hai amount, không gọi 80 USD và 80 EUR là delta 0. Số 2320 là phép cộng chéo đơn vị không có ý nghĩa tiền tệ trong hợp đồng, nên không được dùng nghiệm thu.

**Bài 7:** Import định nghĩa chưa đủ nghiệm thu QA. Xác minh mapping nguồn/space, trạng thái và dependencies, bộ dữ liệu kiểm thử, identity và các lượt consumer trên QA. Trạng thái phù hợp là “đã có quan sát import; dữ liệu/đường runtime QA chưa xác minh”, không là PASS triển khai hay PASS số liệu. Không sao chép credential hoặc coi nguồn DEV và QA mặc nhiên giống nhau.

</details>

## Câu hỏi tự kiểm tra

1. Tại sao một bản sửa upstream ngoài C09 phải xuất hiện trong hồ sơ dù người dùng chọn deploy AM?
2. Data Analysis và Dependency Analysis trả lời khác nhau thế nào?
3. Tại sao danh sách prerequisite không thay danh sách consumer bị tác động?
4. H2 và lỗi mất L04 đều có thể giữ NET khớp; hai ca cần bằng chứng khác nhau nào?
5. Vì sao “định nghĩa đã restore” và “sản phẩm đã phục hồi” không đồng nghĩa?
6. Một bản observed có khóa trùng có nên được gộp tiền rồi so delta dòng không?
7. Nếu chưa xác nhận identity hoặc snapshot, một tổng khớp nên được ghi thế nào?

<details>
<summary>Gợi ý trả lời tự kiểm tra</summary>

1. Phạm vi review phải xét nguồn liên quan và trạng thái chờ của chúng; không giới hạn ở object được chọn. Danh sách runtime cụ thể cần xác minh theo sản phẩm/phiên bản.
2. Đường di chuyển/biến đổi dữ liệu khác với tập quan hệ rộng hơn gồm association/DAC; phải chọn đúng câu hỏi và ghi giới hạn quan sát.
3. Upstream cần cho output tồn tại; downstream có thể hỏng hoặc đổi nghĩa khi nguồn thay. AUDIT minh họa trách nhiệm phía sau.
4. H2 cần so phân loại/hierarchy tại cùng ngữ cảnh; mất L04 cần so tập khóa, số dòng và chứng từ. Grand total đều yếu hơn hai phép kiểm ấy.
5. Còn bộ nguồn, dữ liệu, quyền, lịch và consumer cần xác minh. Khả năng restore còn theo loại object.
6. Không. Trùng làm mất quan hệ một-một; giữ ngoại lệ và kiểm nguyên nhân, không coi tổng nhóm là amount của một dòng.
7. “Số quan sát khớp nhưng ngữ cảnh chưa xác minh”; chưa ghi runtime hay toàn gói đạt.

</details>

## Checklist nghiệm thu hồ sơ DEP-09

- [ ] Định danh tenant/space/object/type và thời điểm kiểm rõ ràng.
- [ ] Bộ C09, bản runtime được chấp nhận và định nghĩa đang sửa được so riêng.
- [ ] Phân biệt thay đổi được phép, prerequisite review và consumer hồi quy.
- [ ] Không còn thay đổi ngoài phạm vi chưa có quyết định; HIER-H2 được xử lý bởi đúng chủ.
- [ ] Rà cả quan hệ dữ liệu, association, DAC và consumer ngoài graph.
- [ ] Unauthorized hoặc giới hạn phân tích có đầu mối xác nhận, không bị ghi thành “không có”.
- [ ] Schema/khóa/NET/COST/currency/tham số giữ đúng hợp đồng.
- [ ] S1/T1/H1/P1 và persona U_A/U_AB được chốt trước so số.
- [ ] U_A đúng 6/5; U_AB đúng 10/9; dòng 0 và ngoại lệ P9 còn nhìn thấy.
- [ ] So tập khóa, tần suất, thuộc tính và tiền từng khóa trước nhóm/tổng.
- [ ] Ca H2, fan-out, mất 0, bù trừ, trùng và NULL có quyết định đúng.
- [ ] Validation, trạng thái từng object và phần hoàn tất một phần được ghi trung thực.
- [ ] Phương án trở lại nêu cả định nghĩa, dữ liệu, quyền và consumer; có phép kiểm sau xử lý.
- [ ] Kết quả oracle khác trạng thái runtime; phần chưa chạy vẫn ghi chưa xác minh.
- [ ] Không có secrets, dữ liệu thật ngoài phạm vi, hành động deploy hoặc mở rộng quyền trong bài.

## 12. Kết luận

Kiểm phụ thuộc trước triển khai không kết thúc ở một sơ đồ không còn lỗi. Nó kết thúc khi có người chịu trách nhiệm cho mỗi đầu vào, mỗi tác động và mỗi điều chưa chứng minh; có bộ số độc lập để bác bỏ một tổng khớp giả; có quyết định dừng trước khi bản sửa ngoài phạm vi trở thành runtime.

Trong DEP-09, phát hiện HIER-H2 và hoãn gói ban đầu là một kết quả kiểm tốt, không phải thất bại của người triển khai. Đường thử tiếp chỉ mở sau khi manifest đúng phạm vi. Trên bộ C09 hợp lệ, NET, khóa, currency và quyền phải giữ nguyên, COST/MARGIN được kiểm riêng, AUDIT cùng consumer cũ không bị bỏ quên. Chưa có runtime SAP thì không ghi bài tập đã chứng minh hệ thống thật.

## Tài liệu tham khảo

Các nguồn sau là tài liệu chính thức SAP. Hành vi sản phẩm được tra theo tài liệu; fixture, graph, C09, lịch, vai trò giả lập và tiêu chí chấp nhận do bài học tự xây dựng. SAP Help có trang tương tác không trả văn bản trực tiếp; các mục tương ứng được đối chiếu qua chỉ mục SAP chính thức và bản SAP-docs công khai. Khi áp dụng cần chọn đúng loại object, space và phiên bản triển khai.

1. [SAP-docs — Saving and Deploying Objects](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/saving-and-deploying-objects-7c0b560.md): phân biệt Save/Deploy, trạng thái và xem xét lineage khi deploy.
2. [SAP-docs — Impact and Lineage Analysis](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/impact-and-lineage-analysis-9da4892.md): Data Analysis, Dependency Analysis, phân tích cột và giới hạn quyền xem.
3. [SAP Learning — Outlining Objects in SAP Datasphere](https://learning.sap.com/courses/exploring-sap-datasphere-1/outlining-objects-in-sap-datasphere_e433cdfd-d2c9-4b74-86ce-526090925d74): bối cảnh loại object và công cụ phân tích quan hệ.
4. [SAP Help — Validating Objects](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/685b1e0785ba430ba3d64702cd4dc1b0.html): ý nghĩa các mức validation.
5. [SAP-docs — Modifying Objects That Have Dependent Objects](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/modifying-objects-that-have-dependent-objects-f315863.md): tác động thay đổi cột/parameter và phối hợp consumer.
6. [SAP-docs — Releasing Stable Views for Consumption](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/releasing-stable-views-for-consumption-5b99e9b.md): hợp đồng ổn định và vòng đời view được release.
7. [SAP-docs — Reviewing and Restoring Object Versions](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/reviewing-and-restoring-object-versions-4f717cc.md): khả năng restore theo loại object và bước validation.
8. [SAP Help — Transporting Content Between Tenants](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/df12666cf98e41248ef2251c564b0166.html?locale=en-US): phạm vi và lựa chọn vận chuyển giữa tenant.
9. [SAP Help — Exporting Content for Sharing with Other Tenants](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/44e775c3b7d24d2483caaf02c598bc21.html?locale=en-US): điều kiện gói định nghĩa/nội dung và phụ thuộc khi export.
