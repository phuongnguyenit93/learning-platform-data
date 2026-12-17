# Thiết kế phân lớp nguồn, xử lý và công bố trong space

> **Trọng tâm bài học:** Thiết kế đường đi từ dòng chứng từ đến số báo cáo sao cho mỗi lớp có một trách nhiệm, một hợp đồng đầu ra và bằng chứng đối chiếu riêng. **Nguyên tắc cốt lõi:** Một tên bắt đầu bằng `IN`, `HV` hay `AM` không bảo đảm dữ liệu đúng hoặc được bảo vệ; phải chứng minh tập khóa, phép tính, tiền tệ, phiên bản và phạm vi người dùng qua từng ranh giới.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Tách trách nhiệm tiếp nhận nguồn, chuẩn hóa, tạo fact dùng lại và cung cấp ngữ nghĩa cho báo cáo.
- Ghi grain, khóa, phép biến đổi và chủ sở hữu cho từng đầu ra, không chỉ liệt kê tên đối tượng.
- Chọn view ảo hoặc đầu ra có lưu trữ bằng yêu cầu vận hành cụ thể, không mặc định mỗi lớp là một bảng sao chép.
- Phân biệt fact view, view được expose và analytic model; không mở toàn bộ lớp trung gian để báo cáo kết nối được.
- Đối chiếu số dòng, khóa chứng từ, số tiền theo currency và ngoại lệ từ nguồn đến người xem.
- Chặn công bố hoặc thay đổi khi chưa đủ bằng chứng; tách khôi phục định nghĩa, khôi phục dữ liệu và thu hồi bản sao.

## 1. Bài toán: có nhiều đối tượng nhưng không biết số đổi ở đâu

Nhóm phân tích nhận dòng bán hàng từ hai hệ nguồn, chuẩn hóa tên cột, bổ sung kênh bán rồi công bố doanh thu và biên cho SAP Analytics Cloud. Báo cáo đầu tiên chạy được nhưng gặp ba vấn đề: một công ty có số tăng sau khi ghép danh mục; hai nguồn có mã chứng từ giống nhau; người kiểm thử không biết đang xem bản nguồn nào. Thêm một view nữa chưa chắc giải quyết được, vì vấn đề là trách nhiệm và hợp đồng của các view chưa rõ.

Trong module **SAP Data Analytics**, phân lớp cần giúp trả lời: dòng nào tạo ra chỉ tiêu, quy tắc nào đã tác động đến nó, ai chịu trách nhiệm cho quy tắc ấy và bằng chứng nào cho phép công bố. Đây không phải bài dựng một hệ thống SAP thật. Mọi tên space, đối tượng, mã chứng từ, chính sách và số dưới đây là tình huống tổng hợp tự xây dựng.

**Phạm vi kỹ thuật:** tình huống thiết kế dùng space loại **SAP HANA Database (Disk and In-Memory)**. Không suy nguyên hành vi view, DAC hoặc persistence trong bài sang file space. Không tạo kết nối, chạy flow, đổi quyền, deploy, publish hay sửa dữ liệu nguồn thực. Mã tham chiếu chỉ tính trên các hằng số tổng hợp, không có thông tin đăng nhập hoặc thao tác mạng.

## 2. Phân lớp là hợp đồng trách nhiệm, không phải cấu trúc bắt buộc

SAP Learning mô tả một cách tiếp cận gồm inbound, harmonization, propagation và reporting. Đó là gợi ý tổ chức mô hình; không phải yêu cầu mọi bài toán phải có đúng bốn bản sao vật lý. Trong bài này, cách gọi ngắn **nguồn → xử lý → công bố** được mở thành bốn vai trò để thấy rõ nơi chuẩn hóa và nơi tạo ngữ nghĩa phân tích. Tham khảo [Outlining Layers in SAP Datasphere](https://learning.sap.com/courses/exploring-sap-datasphere-1/outlining-layers-in-sap-datasphere_a527da49-b140-427d-a759-e03f6ab3a93b).

| Vai trò logic | Trách nhiệm trong thiết kế học tập | Điều không giao cho lớp này |
|---|---|---|
| Tiếp nhận nguồn — inbound | Giữ danh tính nguồn, batch, khóa và giá trị đầu vào; chứng minh nhận đủ phạm vi đã thỏa thuận | Đổi số để tổng khớp, xóa dòng lỗi không để lại bằng chứng |
| Chuẩn hóa — harmonization | Chuẩn tên/kiểu, giữ mã, quy ước dấu và cấu trúc chung; đưa ngoại lệ ra rõ ràng | Tự thay đổi nghĩa chỉ tiêu cho riêng một dashboard |
| Fact dùng lại — propagation | Kết hợp dữ liệu, giữ grain đã chốt, gắn dimension/mapping có kiểm soát và tạo hợp đồng tái sử dụng | Gộp mọi grain thành một bảng rồi để người xem tự đoán cách cộng |
| Ngữ nghĩa tiêu thụ — reporting | Cung cấp measure, dimension, filter và phép tính phân tích đúng ngữ cảnh | Che lỗi upstream bằng format, slicer, DISTINCT hoặc một tổng đã sửa tay |

Không cần một object cho mỗi ô của bảng. Một phép chuẩn hóa đơn giản có thể ở một view, nhưng cần ghi rõ hợp đồng của nó. Ngược lại, hai bộ quy tắc khác chủ sở hữu, khác vòng đời hoặc khác mức bảo đảm không nên bị giấu trong một câu SQL khó kiểm. Chỉ tách thêm khi ranh giới giúp tái sử dụng, kiểm thử, thay đổi hoặc vận hành tốt hơn.

Ba trục cần ghi riêng:

1. **Lớp logic:** đối tượng làm việc gì trong câu chuyện nghiệp vụ.
2. **Dạng thực thi/lưu trữ:** view ảo, dữ liệu đã persist hoặc bảng đích do flow nạp.
3. **Ranh giới truy cập:** ai có quyền vào space, ai mô hình hóa, ai tiêu thụ và chính sách dòng áp dụng trên đường nào.

Tên lớp không tự tạo ba đặc tính còn lại. Một local table không đương nhiên là nguồn thô; một SQL view có thể là chuẩn hóa hoặc fact. Tài liệu [Outlining Objects in SAP Datasphere](https://learning.sap.com/courses/exploring-sap-datasphere-1/outlining-objects-in-sap-datasphere_e433cdfd-d2c9-4b74-86ce-526090925d74) phân biệt local table, remote table, view, flow, analytic model và task chain. Việc chọn chúng phải theo hợp đồng cụ thể, không theo ý nghĩa suy từ tiền tố.

### 2.1. Khi nào nên gộp và khi nào phải tách?

Trong bài, hai nguồn có cách đặt cột khác nhau nên mỗi nguồn có một view chuẩn hóa riêng. Quy tắc tiền báo cáo dùng chung không được đặt lặp lại ở cả hai story. Kênh bán do chủ master data xác nhận nên mapping có phiên bản riêng, không bị viết thành nhiều chuỗi CASE khác nhau trong các báo cáo.

Có thể gộp một projection chỉ đổi tên cột vào một view chuẩn hóa nếu không làm mất khả năng đối chiếu. Cần tách hoặc ít nhất có đầu ra kiểm chứng độc lập khi:

- Một bước có thể nhân/mất dòng, như join text hoặc mapping.
- Một bước đổi grain, như dòng chứng từ thành công ty/kỳ.
- Một bước tạo bản lưu có độ mới khác đầu vào.
- Một nhóm người khác chịu trách nhiệm về quy tắc hoặc việc công bố.
- Một thay đổi cần thử lại nhiều consumer, không chỉ màn hình đang sửa.

Nếu chỉ dùng một nguồn, không enrichment và một báo cáo rất nhỏ, ba view giống nhau có thể chỉ tăng chi phí bảo trì. Tuy nhiên, bỏ view dư không có nghĩa bỏ hợp đồng khóa, phạm vi, kiểu và bằng chứng nguồn.

## 3. Hồ sơ cho từng lớp trước khi mở trình mô hình

Một dòng của sổ hợp đồng cần đủ để người khác kiểm tra đầu ra mà không đọc suy đoán toàn bộ mô hình. Bài sử dụng `FIN_LAB` làm tên space thiết kế; đây không phải cấu hình có sẵn.

| Đối tượng minh họa | Grain và đầu vào | Hợp đồng đầu ra | Chủ trách nhiệm | Cách dùng dự kiến |
|---|---|---|---|---|
| `IN_SALES_A_V1`, `IN_SALES_B_V1` | Dòng extract từ ERP_A/ERP_B tại S1 | Giữ khóa, amount, cost, trạng thái, năm/kỳ và dấu vết nguồn | Chủ tích hợp của từng nguồn | Nội bộ nhóm kỹ thuật được phép |
| `HV_SALES_A_V1`, `HV_SALES_B_V1` | Một dòng vào tương ứng một dòng chuẩn | Chuẩn tên/kiểu theo schema V1, không đổi giá trị tiền hoặc gộp khóa | Chủ chuẩn hóa tài chính | Nguồn cho view hợp nhất |
| `HV_SALES_ALL_V1` | Nối các dòng chuẩn từ hai nguồn | Giữ đủ SOURCE; 14 dòng S1 theo fixture | Chủ tích hợp liên nguồn | Nội bộ, chưa là sản phẩm cho người xem |
| `FV_SALES_ITEM_V1` | Dòng đã thuộc lát nghiệp vụ hợp lệ, làm giàu M1 | Grain dòng chứng từ; mỗi khóa đúng một lần; giữ ngoại lệ kênh | Chủ data product tài chính | Fact source của mô hình phân tích |
| `AM_SALES_CONTROL_V1` | Fact và chiều/kênh được duyệt | NET, COST, MARGIN và MARGIN_PCT đúng currency/ngữ cảnh | Chủ chỉ tiêu báo cáo | Đường live được hỗ trợ tới SAC |
| `CV_SALES_RECON_V1` — chỉ khi có nhu cầu riêng | Cùng grain dòng, schema đối chiếu đã duyệt | Hợp đồng quan hệ phục vụ đối chiếu, không giả là đầy đủ ngữ nghĩa AM | Chủ gói đối chiếu | Chỉ xem xét expose sau kiểm riêng |

`IN_...` có thể được hiện thực bằng cách lấy dữ liệu phù hợp nguồn và phiên bản. Bài không chỉ định một connector hay flow cho một hệ SAP đang vận hành. Trước khi triển khai thật phải xác nhận **source/release/object/interface/mode** được hỗ trợ, không coi tên bảng minh họa là tên CDS hoặc bảng chuẩn của SAP.

Sổ hợp đồng còn cần lưu:

- Khóa dòng, khóa chứng từ, tập trường được công bố và kiểu của từng trường.
- Định nghĩa NET/COST, dấu của giao dịch đảo và currency gắn với amount.
- Batch/checkpoint, thời điểm nguồn và version của định nghĩa/mapping.
- Chính sách người xem; trạng thái bằng chứng danh tính hiệu lực.
- Ngưỡng chấp nhận và danh sách ngoại lệ được phép giữ lại.
- Consumer phụ thuộc và người có quyền quyết định thay đổi hợp đồng.

**Không lấy tên doanh thu làm định nghĩa.** Trong fixture, NET là số tiền thuần đã có dấu từ extract học tập, COST cũng đã có dấu; MARGIN = NET − COST. Bài không quy định lại cách hạch toán của một doanh nghiệp hay tính doanh thu từ toàn bộ sổ cái.

### 3.1. Khóa không được mất khi đổi lớp

Khóa dòng đầy đủ của fixture là:

```text
SOURCE + CLIENT + LEDGER + COMPANY + FISCAL_YEAR + DOCUMENT + ITEM
```

Khóa chứng từ bỏ ITEM nhưng vẫn giữ các thành phần phạm vi còn lại. `RID` L01–L14 chỉ là nhãn giúp đọc bảng trong bài, không thay thế khóa kỹ thuật nguồn. Snapshot S1 là ngữ cảnh đối chiếu, không phải một phần khóa để hợp thức hóa việc nối hai bản thay thế của cùng dòng.

Một mã chứng từ D001 có thể hợp lệ ở hai nguồn. Sau union, bỏ SOURCE vì “mọi dòng đều là tài chính” làm mất định danh. Cũng không được thay khóa bằng SOURCE + DOCUMENT nếu công ty, năm hoặc client còn là phần phạm vi cần thiết theo hợp đồng nguồn thực.

## 4. Dữ kiện case LAYER-07: cùng chứng từ, cùng mốc, khác phạm vi người xem

### 4.1. Hợp đồng và dữ kiện chung

Nhóm cần báo cáo bán hàng kỳ 011, năm tài chính 2026 theo công ty, kênh và tiền tệ; có thể truy lại dòng đóng góp. Hai hệ ERP_A và ERP_B đưa vào cùng bộ extract tổng hợp S1. Mục tiêu không phải hợp nhất số tiền các đồng tiền hoặc lập báo cáo tài chính pháp định.

| Thành phần | Giá trị của case |
|---|---|
| Space thiết kế | FIN_LAB, HANA Database; không phải file space |
| CLIENT / LEDGER | 100 / 0L ở mọi dòng fixture |
| Snapshot nguồn | S1, SOURCE_AS_OF = 2026-11-30T18:00:00+07:00 |
| Phạm vi nghiệp vụ | FISCAL_YEAR = 2026, PERIOD = 011, STATE = POSTED |
| Persona mô phỏng U_A | Được phép A100 |
| Persona mô phỏng U_AB | Được phép A100 và B200 |
| C300 | Không thuộc phạm vi hai persona; vẫn có trong tập thô do nhóm kỹ thuật được phép kiểm |
| Mapping kênh | M1, duy nhất theo SOURCE/COMPANY/CUSTOMER |
| Quy tắc tiền | Giữ currency USD/EUR, không quy đổi; đối chiếu giá trị nền, không bù chéo đồng tiền |
| Dung sai fixture | 0 cent theo khóa và theo nhóm; thiếu/thừa/trùng khóa đều không chấp nhận |
| Ngoại lệ được nêu | C99 chưa có kênh, giữ trong nhóm MISSING_CHANNEL; chưa đạt yêu cầu kênh đầy đủ |

Năm/kỳ là thuộc tính tài chính có sẵn của extract. Không suy kỳ 011 bằng cách lấy tháng từ ngày ghi nhận. Các mã company, customer, state và hai persona đều giả lập; không phải tài khoản hoặc chính sách SAP thật.

### 4.2. Mười bốn dòng đầu vào

NET và COST trong bảng dùng đơn vị của cột CURR, không phải cent. Mọi dòng cùng CLIENT 100, LEDGER 0L, SNAPSHOT S1; hai nguồn chỉ khác giá trị SOURCE. Bảng đã dùng tên cột chuẩn để dễ đọc, còn việc ánh xạ tên từ hai nguồn được ghi ở mục 5.

| RID | SOURCE | COMPANY | DOCUMENT | ITEM | FY | PERIOD | STATE | CURR | NET | COST | CUSTOMER |
|---|---|---|---|---|---:|---|---|---|---:|---:|---|
| L01 | ERP_A | A100 | D001 | 10 | 2026 | 011 | POSTED | USD | 1000 | 600 | C01 |
| L02 | ERP_A | A100 | D001 | 20 | 2026 | 011 | POSTED | USD | 200 | 120 | C02 |
| L03 | ERP_A | A100 | D002 | 10 | 2026 | 011 | POSTED | USD | -100 | -60 | C01 |
| L04 | ERP_A | A100 | D003 | 10 | 2026 | 011 | POSTED | USD | 0 | 0 | C03 |
| L05 | ERP_A | A100 | D004 | 10 | 2026 | 011 | POSTED | EUR | 300 | 180 | C99 |
| L06 | ERP_B | A100 | D001 | 10 | 2026 | 011 | POSTED | USD | 400 | 260 | C01 |
| L07 | ERP_B | B200 | D005 | 10 | 2026 | 011 | POSTED | USD | 500 | 350 | C10 |
| L08 | ERP_B | B200 | D006 | 10 | 2026 | 011 | POSTED | EUR | 200 | 140 | C11 |
| L09 | ERP_B | B200 | D007 | 10 | 2026 | 011 | POSTED | USD | -50 | -35 | C10 |
| L10 | ERP_A | C300 | D008 | 10 | 2026 | 011 | POSTED | USD | 700 | 490 | C20 |
| L11 | ERP_A | A100 | D009 | 10 | 2026 | 012 | POSTED | USD | 900 | 630 | C01 |
| L12 | ERP_A | A100 | D010 | 10 | 2026 | 011 | DRAFT | USD | 600 | 420 | C02 |
| L13 | ERP_A | A100 | D011 | 10 | 2025 | 011 | POSTED | USD | 800 | 560 | C01 |
| L14 | ERP_A | A100 | D012 | 10 | 2026 | 010 | POSTED | USD | 150 | 90 | C04 |

L01 và L02 là hai dòng của cùng chứng từ ERP_A/D001. L06 không phải bản sao của L01: nó thuộc ERP_B. L03/L09 có dấu âm hợp lệ; không loại chúng chỉ để NET lớn hơn. L04 bằng 0 vẫn là dòng/chứng từ phải truy vết.

### 4.3. Mapping kênh M1

Đây là mapping tĩnh cho S1. Nếu mô hình thực dùng thời gian hiệu lực, khóa/ngày tra và quy tắc tại ranh giới phải được bổ sung vào hợp đồng, không dùng nguyên schema nhỏ này cho mọi nguồn.

| SOURCE | COMPANY | CUSTOMER | CHANNEL |
|---|---|---|---|
| ERP_A | A100 | C01 | DIRECT |
| ERP_A | A100 | C02 | PARTNER |
| ERP_A | A100 | C03 | DIRECT |
| ERP_B | A100 | C01 | WEB |
| ERP_B | B200 | C10 | WEB |
| ERP_B | B200 | C11 | PARTNER |
| ERP_A | C300 | C20 | DIRECT |

C99 không có mapping. Phép làm giàu phải giữ L05/300 EUR, để CHANNEL trống kèm cờ MISSING_CHANNEL. Nhãn “Chưa có kênh” có thể dùng khi trình bày nhưng không biến thành một khách hàng hoặc khóa nguồn mới. Không dùng inner join làm L05 biến mất.

### 4.4. Luồng thiết kế và điểm chặn

```mermaid
flowchart TD
    A["IN: 14 dòng S1 từ hai nguồn"] --> B["HV từng nguồn: chuẩn schema và giữ giá trị thô"]
    B --> C["HV_ALL: union có SOURCE và kiểm khóa"]
    C --> D["Lát nghiệp vụ: FY 2026, kỳ 011, POSTED"]
    M["Mapping kênh M1 có chủ sở hữu"] --> E["FV_ITEM: left join và cờ thiếu kênh"]
    D --> E
    E --> G["Cổng chất lượng: khóa, giá trị, currency và số lần khớp"]
    G --> H{"Đủ bằng chứng cho hợp đồng?"}
    H -->|Có| I["AM: measure, dimension và ngữ cảnh phân tích"]
    P["Chính sách hai persona được duyệt"] --> I
    I --> J["Đường tiêu thụ mục tiêu: U_A và U_AB"]
    J --> K["Đối chiếu khóa, nhóm, tổng và ngoại lệ"]
    H -->|Chưa| X["Giữ phiên bản chưa đạt, không công bố"]
    K --> L["Ghi kết luận có giới hạn và phiên bản"]
```

Sơ đồ là luồng trách nhiệm, không mô phỏng thứ tự vật lý optimizer. Node chính sách cũng không phải chỉ dẫn đặt một filter giao diện thay DAC. Quyền phải được người phụ trách xác nhận trên đường tiêu thụ thực trước khi nghiệm thu runtime.

## 5. Thiết kế lớp nguồn và lớp chuẩn hóa không làm mất bằng chứng

### 5.1. Tiếp nhận: giữ tính toàn vẹn trước khi làm đẹp

Ở inbound, cần biết dữ liệu đến từ source nào, mốc nào và có bao nhiêu dòng trong phạm vi extract. Nếu nguồn là remote table, “đã có định nghĩa” không đồng nghĩa đã giữ một ảnh chụp lịch sử. Nếu nạp vào bảng, cần hợp đồng nạp/khóa/batch và hành vi chạy lại. Không đổi union thành cơ chế retry dedup ngầm.

Tại S1, ERP_A có 10 dòng và ERP_B có 4 dòng. Đó là số kiểm của fixture, không phải ngưỡng phần mềm. Nhóm kỹ thuật có thể dùng chúng để kiểm nhận đủ. Sau lọc nghiệp vụ, việc còn ít dòng hơn là hợp lệ nếu giải thích được chính xác những dòng bị loại; không được so 14 với 9 rồi kết luận thiếu năm dòng.

Giữ raw giúp phân biệt lỗi đã có ở đầu vào với lỗi do chuẩn hóa. Tuy nhiên, giữ raw không có nghĩa giữ vô hạn hoặc cho mọi modeler xem. Chính sách lưu giữ và quyền của nhóm xử lý được xác định riêng, theo dữ liệu thực được phép sử dụng.

### 5.2. Chuẩn schema: ghi mapping cột, kiểu và quy tắc

| Khái niệm chuẩn | Cột nguồn A giả lập | Cột nguồn B giả lập | Quy tắc học tập |
|---|---|---|---|
| COMPANY | A_COMPANY | B_COMPANY_CODE | Text; không chuyển thành số |
| DOCUMENT / ITEM | A_DOC / A_LINE | B_DOCUMENT / B_ITEM | Giữ chuỗi và phạm vi SOURCE/CLIENT/LEDGER/FY |
| FISCAL_YEAR / PERIOD | A_FY / A_PERIOD | B_YEAR / B_PERIOD | Dùng thuộc tính kỳ từ nguồn, không suy lại bằng tháng |
| NET / COST | A_NET / A_COST | B_NET / B_COST | Số có dấu; trong schema thực chọn DECIMAL đủ miền/scale đã xác minh |
| CURRENCY | A_CURR | B_CURRENCY | Mã đi cùng amount; đổi nhãn không phải chuyển đổi tiền |
| SOURCE / SNAPSHOT | Giá trị ERP_A/S1 của extract | Giá trị ERP_B/S1 của extract | Dấu vết nguồn và ngữ cảnh; không nhúng secret vào trường provenance |

Các tên A_/B_ chỉ mô tả hai schema tưởng tượng. Không phải tên kỹ thuật của hệ SAP. Trong thiết kế thực cần bảng mapping rõ nguồn nào cung cấp đơn vị, số đã scale hay chưa, sign đã áp hay chưa và giá trị không chuyển kiểu được sẽ đi đâu.

[SAP Learning — Working with Views for Harmonization](https://learning.sap.com/courses/exploring-sap-datasphere-1/working-with-views-for-harmonization_b9a554a9-e55e-49a3-84a5-c1481d0dc58d) mô tả view dùng để chuẩn hóa và dùng lại. Trong case này, view chuẩn hóa không nhân hệ số tiền, không gộp dòng, không tính tỷ lệ tổng và không áp ngầm bộ lọc chỉ hợp một story. Những quy tắc ấy phải có vị trí và kiểm thử nhìn thấy được.

Nếu NET của một dòng không chuyển sang kiểu số được, cần giữ dữ liệu gốc được phép và ghi lỗi parse. `NULL` hoặc lỗi chuyển kiểu không được tự thay bằng 0. Bộ tiền đã duyệt chỉ được công bố khi hợp đồng chất lượng thỏa; tổng của phần biết phải mang trạng thái riêng.

### 5.3. Union: giữ nguồn và phân biệt dòng hợp lệ với bản sao

Sau chuẩn hóa, `HV_SALES_ALL_V1` cần 14 dòng ở S1, 14 khóa đầy đủ. Giữ toàn bộ các dòng hợp lệ của hai extract; kiểm trùng dựa trên khóa đã thỏa thuận trước khi coi đầu ra dùng lại được. Việc dùng UNION/UNION ALL trong triển khai cần khớp quy tắc giữ dòng, không lấy phép khử trùng toàn bộ bản ghi làm quy tắc nghiệp vụ. Nguồn [Working with Views to Combine Data](https://learning.sap.com/courses/exploring-sap-datasphere-1/working-with-views-for-propagation_e954780f-3b00-4d69-a29a-eecdff6cf192) giải thích các phép kết hợp.

Với U_A sau chọn phạm vi, có 6 dòng và 6 khóa đầy đủ. Nếu quên SOURCE trong khóa dòng thì L01/L06 trùng khóa tưởng tượng; chỉ còn 5 khóa phân biệt. Ở mức chứng từ, khóa không SOURCE còn 4 trong khi khóa đầy đủ là 5. Không xử lý bằng cách giữ dòng có amount lớn hơn: hai dòng đều hợp lệ.

Nếu dữ liệu vào thật sự có bản sao cùng khóa, dừng kết luận fact một-dòng-một-khóa. Ghi batch, khóa, số lần và phạm vi cần xử lý cho chủ tích hợp. Không tự chọn MIN/MAX hoặc sửa amount để làm tổng khớp.

## 6. Tạo fact dùng lại: grain, mapping và ngoại lệ

### 6.1. Tách phạm vi nghiệp vụ khỏi phạm vi quyền

Bộ lọc FY 2026 / kỳ 011 / POSTED giữ L01–L10: **10 dòng**. L11 ngoài kỳ, L12 chưa POSTED, L13 ngoài năm và L14 ngoài kỳ bị loại bởi hợp đồng báo cáo. C300/L10 vẫn là dữ liệu thuộc lát nghiệp vụ, nhưng không được hai persona đọc theo chính sách case.

Sau đó:

- U_A kỳ vọng L01–L06: 6 dòng, 5 chứng từ.
- U_AB kỳ vọng L01–L09: 9 dòng, 8 chứng từ.
- L10 thuộc C300 không được xuất hiện trong hai kết quả người xem.

Việc tách này tránh hai kết luận sai: “C300 bị xóa ở chuẩn hóa” và “lọc company ở story đã chứng minh quyền dòng”. Trong mô phỏng, hàm chọn company chỉ tạo oracle kỳ vọng. Nó không thực thi cơ chế bảo mật của Datasphere.

### 6.2. Làm giàu theo M1 mà không đổi số lần xuất hiện

`FV_SALES_ITEM_V1` ghép trái theo SOURCE/COMPANY/CUSTOMER với M1 đã kiểm duy nhất. Dữ liệu thỏa lát nghiệp vụ có 10 dòng trước và sau join; từng khóa xuất hiện đúng một lần. L05 không khớp mapping nhưng còn nguyên. Việc công bố theo kênh phải kèm ngoại lệ 300 EUR này.

| Mức xem U_AB | Dòng đóng góp | NET | COST | MARGIN | Ghi chú |
|---|---|---:|---:|---:|---|
| A100 / USD / DIRECT | L01, L03, L04 | 900 | 540 | 360 | Giữ dòng âm và dòng 0 |
| A100 / USD / PARTNER | L02 | 200 | 120 | 80 | Cùng chứng từ ERP_A/D001 với L01 |
| A100 / USD / WEB | L06 | 400 | 260 | 140 | ERP_B/D001, không phải bản sao L01 |
| A100 / EUR / MISSING_CHANNEL | L05 | 300 | 180 | 120 | Ngoại lệ master data còn mở |
| B200 / USD / WEB | L07, L09 | 450 | 315 | 135 | Không bỏ dòng âm L09 |
| B200 / EUR / PARTNER | L08 | 200 | 140 | 60 | Không cộng EUR vào USD |

Một ca riêng: thêm một mapping thứ hai cho ERP_A/A100/C01. L01 và L03 đều khớp hai lần. U_A thành 8 dòng và NET/COST USD 2400/1460 thay vì 1500/920; U_AB thành 11 dòng và USD 2850/1775 thay vì 1950/1235. EUR không đổi. Sửa đúng khóa mapping hoặc quy tắc chọn bản ghi; không chia tổng theo hệ số vì dòng không bị nhân đồng đều.

### 6.3. Có cần lưu kết quả xử lý?

Thiết kế ban đầu của case dùng view để thấy rõ đường truy vết và tránh thêm một checkpoint. Chỉ cân nhắc persistence hoặc bảng đích khi có bằng chứng về tải nguồn, thời gian chạy, cửa sổ xử lý hoặc nhu cầu giữ mốc; phải bổ sung chủ refresh, độ mới, dung lượng và kiểm soát chạy lại.

[SAP Learning — Working with Transformation Flows](https://learning.sap.com/courses/exploring-sap-datasphere-1/working-with-transformation-flows_fa35d108-2f2f-4fcb-b29f-30109e22bd30) mô tả flow đọc dữ liệu đã có và ghi kết quả vào local table. Không được coi sơ đồ view ảo và flow ghi bảng là hai cách có cùng hành vi vận hành. Với flow cần kiểm load type, khóa và tác động chạy lại; với view ảo cần kiểm mốc của nguồn thực được đọc.

Đặc biệt, không lấy một view được bảo vệ theo persona làm nguồn cho flow rồi mặc định có thể tạo bản lưu tổng quát. [Creating a Transformation Flow](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/f7161e6c20204672ac4a6d90c81762e4.html?locale=en-US&version=LATEST) có điều kiện và giới hạn nguồn, gồm view có DAC hoặc tiêu thụ view được bảo vệ. Phương án phải được thiết kế đúng tính năng hỗ trợ, không tìm đường khác để bỏ bảo vệ.

Một quyết định persistence luôn có hai cửa: **kết quả/phiên bản dữ liệu** và **quyền của đường đọc bản lưu**. View chạy nhanh hơn nhưng giữ S0 trong khi AM được gắn nhãn S1 chưa đạt case. Tài liệu [Persisting and Monitoring Views](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/9af04c990f294fd28c00f46763dd8b0d.html) cũng nêu các thay đổi có thể ảnh hưởng trạng thái persistence; phải kiểm sau thay đổi, không giả định bản lưu còn nguyên.

## 7. Công bố: chọn đúng hợp đồng cho người tiêu thụ

### 7.1. Fact source và analytic model không phải một đối tượng

Fact mô tả dữ liệu đo được ở grain đã chọn, còn analytic model cung cấp ngữ cảnh phân tích. Trong case, NET/COST là tiền có dấu theo currency; MARGIN được dẫn từ hai thành phần; MARGIN_PCT tại một nhóm bằng tổng MARGIN chia tổng NET nếu mẫu khác 0. Không SUM hay AVG phần trăm của các dòng/kênh để tạo tỷ lệ công ty.

[SAP Learning — Working with Analytic Models](https://learning.sap.com/courses/exploring-sap-datasphere-1/working-with-analytic-models_c7cf24f2-5b59-4fe4-b992-08dc0376f294) mô tả fact source, dimension và measure của AM, gồm cách calculated measure được tính sau aggregation. Việc gán đúng tên measure vẫn cần đối chiếu phép tính và các mức drill-down. Một AM trên fact sai grain chỉ giúp tiêu thụ sai số thuận tiện hơn.

| Người xem / nhóm tiền | Số dòng | Chứng từ phân biệt | NET | COST | MARGIN | MARGIN_PCT |
|---|---:|---:|---:|---:|---:|---:|
| U_A / USD | 5 | 4 | 1500 | 920 | 580 | 38.666667% |
| U_A / EUR | 1 | 1 | 300 | 180 | 120 | 40.000000% |
| U_AB / USD | 7 | 6 | 1950 | 1235 | 715 | 36.666667% |
| U_AB / EUR | 2 | 2 | 500 | 320 | 180 | 36.000000% |

Số chứng từ theo currency có thể cộng trong fixture này vì mỗi chứng từ chỉ dùng một currency theo dữ kiện đã công bố; không suy quy tắc đó cho nguồn khác. Ngược lại, số chứng từ theo kênh không cộng được một cách tổng quát: ERP_A/D001 đóng góp cả DIRECT và PARTNER. Mỗi lần đổi grain phải tính lại distinct từ tập khóa phù hợp.

Dòng 0 L04 riêng có NET 0, COST 0, MARGIN 0 và tỷ lệ chưa xác định theo hợp đồng. Nhóm rỗng không phải một dòng giao dịch có amount 0. Mẫu số 0 và amount NULL cần trạng thái riêng, không ép cùng thành 0%.

### 7.2. Không bật expose cho mọi lớp

Đường dự kiến là SAC tiêu thụ `AM_SALES_CONTROL_V1` qua cách được hỗ trợ. Không cần bật Expose for Consumption cho mọi view trung gian chỉ để AM sử dụng. View relational được expose qua OData/ODBC/JDBC và analytic model là các hợp đồng khác nhau; cần tra đúng loại đối tượng và client. [Exposing Data For Consumption](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/40ec77ec24f244279a81448969a7e769.html) phân biệt các đường này; AM được expose theo cơ chế của loại đối tượng, không có nghĩa mọi bảng bên dưới được công bố.

Nếu cần gói SQL đối chiếu, thiết kế riêng `CV_SALES_RECON_V1` với schema, grain, người nhận và số kiểm đã duyệt. Không thay AM bằng internal artifact hoặc raw table rồi tuyên bố giữ nguyên đầy đủ variable/hierarchy/measure/quyền. Cũng không suy một phiên xem được số trong Data Builder đã kiểm chứng đúng đường SAC.

**Công bố trong bài là thiết kế sản phẩm được phép dùng, không phải thao tác đã thực hiện.** Việc deploy làm định nghĩa có hiệu lực kỹ thuật; phê duyệt nghiệp vụ, quyền và phân phối vẫn là các cửa riêng.

### 7.3. Ranh giới quyền trong cùng một space

Phân lớp trong FIN_LAB không tạo các vùng tin cậy độc lập chỉ bằng tiền tố object. Nhóm modeler được giao xử lý dữ liệu thô phải là nhóm kỹ thuật được tin cậy, với quyền hiệu lực được quản trị viên xác nhận. Người chỉ cần báo cáo không được thêm quyền mô hình hóa trong space nguồn để “đỡ lỗi kết nối”.

Tài liệu [Securing Data with Data Access Controls](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Access-Control/securing-data-with-data-access-controls-a032e51.md) lưu ý giới hạn bảo vệ khi view còn trong space của nó và việc thực thi tại ranh giới chia sẻ/tiêu thụ. Vì thế bài không dùng preview của modeler cùng space làm bằng chứng đủ cho hai persona. Nếu hai nhóm người thực sự cần cách ly quyền xử lý thô, phải xem xét lại thiết kế spaces và vai trò, không chỉ thêm một HV nữa.

Cần nghiệm thu riêng: quyền thao tác đối tượng, chính sách dòng, danh tính hiệu lực của kết nối và audience của bản dữ liệu được lưu/xuất. Không đưa hướng dẫn truy cập dữ liệu ngoài quyền vào quy trình kiểm. Khi xuất hiện dòng C300 ở kết quả U_A/U_AB, dừng đọc thêm và phân phối, giữ bằng chứng tối thiểu rồi chuyển đúng chủ dữ liệu/quản trị truy cập.

## 8. Bridge đối chiếu: mỗi thay đổi số dòng phải giải thích được

| Điểm quan sát | Phạm vi | Dòng kỳ vọng | Chứng cứ khóa và số cần giữ |
|---|---|---:|---|
| B0 — inbound | ERP_A + ERP_B, S1 | 14 | A=10, B=4; đủ khóa và giá trị như bảng nguồn |
| B1 — schema chung | Cùng 14 dòng | 14 | Khóa đầy đủ không đổi; không lỗi parse, không đổi dấu/currency |
| B2 — lát nghiệp vụ | FY 2026/011/POSTED, chưa theo persona | 10 | L01–L10; loại đúng L11–L14 với lý do riêng |
| B3 — làm giàu M1 | Cùng lát B2 | 10 | Mỗi khóa một lần; chỉ L05 thiếu kênh trong lát này |
| B4-A — người xem | U_A trên cùng S1/M1 | 6 | L01–L06; 5 chứng từ; nhóm tiền khớp mục 7 |
| B4-AB — người xem | U_AB trên cùng S1/M1 | 9 | L01–L09; 8 chứng từ; không có C300 |
| B5 — AM/SAC | Từng persona, cùng truy vấn nghiệp vụ | Theo grain kết quả | Nhóm/measure khớp; không so số hàng tổng hợp với số dòng fact |

B5 có thể trả bốn dòng công ty/currency hoặc các nhóm kênh, không phải 9 dòng chi tiết. Điều đó không tự chứng minh mất dòng. Khi cam kết truy vết dòng, cần bằng chứng chi tiết được phép từ fact/đường đối chiếu và liên kết với nhóm báo cáo. Nếu chỉ được phép thu đầu ra tổng hợp, nêu giới hạn đó thay vì tự bịa log chi tiết.

Trình tự kiểm cho một cặp tầng:

1. Khóa ngữ cảnh: source, version, batch, kỳ, trạng thái và người/phạm vi đọc.
2. Kiểm NULL trong khóa, số lần xuất hiện và lỗi kiểu trước phép join so sánh.
3. So tập khóa hai chiều, phân loại thiếu/thừa; không dùng amount làm điều kiện ghép.
4. So currency/thuộc tính có nghĩa rồi NET/COST theo cùng khóa.
5. Tính signed delta và tổng trị tuyệt đối delta trong từng currency; không bù hai tiền tệ.
6. So nhóm phù hợp và tính lại tỷ lệ từ thành phần; lưu ngoại lệ và mức kết luận.

Ca riêng: L01 tăng 25 USD, L02 giảm 25 USD. NET/COST/margin/tỷ lệ của A100/USD vẫn khớp, tập khóa vẫn đủ nhưng hai giá trị dòng sai. Signed delta bằng 0, tổng trị tuyệt đối delta NET bằng 50 USD. Chỉ nhìn dashboard tổng không đủ nghiệm thu mức dòng.

## 9. Oracle cục bộ để tự kiểm thiết kế

Đoạn JavaScript sau tự chứa fixture, chỉ làm việc trong bộ nhớ. Có thể dùng Node.js để kiểm số học tham chiếu; không cài thư viện, kết nối SAP, đọc tệp hay gọi mạng. Bộ so minh họa dùng đầy đủ khóa đã chốt. `selectPersona` chỉ tạo kỳ vọng học tập, **không phải DAC hay cách thay thế kiểm soát quyền**. Dữ liệu tiền của case là số nguyên đơn vị currency trong miền an toàn của JavaScript; nếu dùng tiền lẻ/dữ liệu lớn phải chọn biểu diễn chính xác phù hợp, không suy Number thay DECIMAL cho mọi báo cáo.

```javascript
'use strict';
const sourceRows = [
  ['L01','ERP_A','A100','D001','10',2026,'011','POSTED','USD',1000,600,'C01'],
  ['L02','ERP_A','A100','D001','20',2026,'011','POSTED','USD',200,120,'C02'],
  ['L03','ERP_A','A100','D002','10',2026,'011','POSTED','USD',-100,-60,'C01'],
  ['L04','ERP_A','A100','D003','10',2026,'011','POSTED','USD',0,0,'C03'],
  ['L05','ERP_A','A100','D004','10',2026,'011','POSTED','EUR',300,180,'C99'],
  ['L06','ERP_B','A100','D001','10',2026,'011','POSTED','USD',400,260,'C01'],
  ['L07','ERP_B','B200','D005','10',2026,'011','POSTED','USD',500,350,'C10'],
  ['L08','ERP_B','B200','D006','10',2026,'011','POSTED','EUR',200,140,'C11'],
  ['L09','ERP_B','B200','D007','10',2026,'011','POSTED','USD',-50,-35,'C10'],
  ['L10','ERP_A','C300','D008','10',2026,'011','POSTED','USD',700,490,'C20'],
  ['L11','ERP_A','A100','D009','10',2026,'012','POSTED','USD',900,630,'C01'],
  ['L12','ERP_A','A100','D010','10',2026,'011','DRAFT','USD',600,420,'C02'],
  ['L13','ERP_A','A100','D011','10',2025,'011','POSTED','USD',800,560,'C01'],
  ['L14','ERP_A','A100','D012','10',2026,'010','POSTED','USD',150,90,'C04']
];
const raw = sourceRows.map(([id,src,company,doc,item,fy,period,state,ccy,net,cost,customer]) =>
  ({id,src,client:'100',ledger:'0L',company,doc,item,fy,period,state,ccy,
    net,cost,customer,snapshot:'S1'}));
const m1 = [
  ['ERP_A','A100','C01','DIRECT'], ['ERP_A','A100','C02','PARTNER'],
  ['ERP_A','A100','C03','DIRECT'], ['ERP_B','A100','C01','WEB'],
  ['ERP_B','B200','C10','WEB'], ['ERP_B','B200','C11','PARTNER'],
  ['ERP_A','C300','C20','DIRECT']
];
const k = r => JSON.stringify([r.src,r.client,r.ledger,r.company,r.fy,r.doc,r.item]);
const dk = r => JSON.stringify([r.src,r.client,r.ledger,r.company,r.fy,r.doc]);
const mk = a => JSON.stringify(a);
function expect(ok, label) { if (!ok) throw new Error(label); }
function unique(rows) {
  const keys = rows.map(k);
  expect(rows.every(r => [r.src,r.client,r.ledger,r.company,r.fy,r.doc,r.item]
    .every(v => v !== null && v !== undefined && v !== '')), 'null/empty key');
  expect(new Set(keys).size === rows.length, 'duplicate line key');
}
function moneyValid(rows) {
  expect(rows.every(r => Number.isSafeInteger(r.net) && Number.isSafeInteger(r.cost)
    && ['USD','EUR'].includes(r.ccy)), 'unknown/invalid money');
}
const businessSlice = rows => rows.filter(r =>
  r.snapshot === 'S1' && r.fy === 2026 && r.period === '011' && r.state === 'POSTED');
function selectPersona(rows, who) {
  const policy = {U_A:['A100'], U_AB:['A100','B200']};
  expect(Object.hasOwn(policy, who), 'unknown persona');
  return rows.filter(r => policy[who].includes(r.company));
}
function enrich(rows, mapping, validate = true) {
  const mapKeys = mapping.map(a => mk(a.slice(0,3)));
  if (validate) expect(new Set(mapKeys).size === mapping.length, 'duplicate mapping');
  return rows.flatMap(r => {
    const hits = mapping.filter(a => mk(a.slice(0,3)) === mk([r.src,r.company,r.customer]));
    return hits.length ? hits.map(a => ({...r,channel:a[3],missingChannel:false}))
      : [{...r,channel:null,missingChannel:true}];
  });
}
function controls(rows) {
  unique(rows); moneyValid(rows);
  const groups = new Map();
  for (const r of rows) {
    const key = mk([r.company,r.ccy]);
    if (!groups.has(key)) groups.set(key, {company:r.company,ccy:r.ccy,rows:0,
      net:0,cost:0,docs:new Set()});
    const g = groups.get(key);
    g.rows++; g.net += r.net; g.cost += r.cost; g.docs.add(dk(r));
  }
  return [...groups.values()].map(g => ({company:g.company,ccy:g.ccy,
    rows:g.rows,documents:g.docs.size,net:g.net,cost:g.cost,
    margin:g.net-g.cost,pct:g.net === 0 ? null : 100*(g.net-g.cost)/g.net}));
}
function sumCurrency(rows, ccy, field) {
  moneyValid(rows);
  return rows.filter(r => r.ccy === ccy).reduce((s,r) => s+r[field],0);
}
function compare(expected, observed) {
  unique(expected); unique(observed); moneyValid(expected); moneyValid(observed);
  const a = new Map(expected.map(r => [k(r),r]));
  const b = new Map(observed.map(r => [k(r),r]));
  const missing = [...a.keys()].filter(key => !b.has(key));
  const extra = [...b.keys()].filter(key => !a.has(key));
  const changed = []; const absNetByCurrency = {};
  for (const [key, e] of a) {
    if (!b.has(key)) continue;
    const o = b.get(key);
    if (e.ccy !== o.ccy || e.fy !== o.fy || e.period !== o.period || e.state !== o.state) {
      changed.push({id:e.id,type:'ATTR'}); continue;
    }
    if (e.net !== o.net || e.cost !== o.cost) {
      changed.push({id:e.id,type:'MONEY'});
      absNetByCurrency[e.ccy] = (absNetByCurrency[e.ccy] || 0) + Math.abs(o.net-e.net);
    }
  }
  return {missing,extra,changed,absNetByCurrency};
}
function mustThrow(fn, label) {
  let threw = false; try { fn(); } catch (_) { threw = true; }
  expect(threw, label);
}
unique(raw); moneyValid(raw);
expect(raw.length === 14 && raw.filter(r=>r.src==='ERP_A').length === 10, 'B0');
const slice = businessSlice(raw);
expect(slice.length === 10, 'B2');
const fact = enrich(slice,m1);
expect(fact.length === 10 && fact.filter(r=>r.missingChannel).map(r=>r.id).join() === 'L05','B3');
const ua = selectPersona(fact,'U_A'), uab = selectPersona(fact,'U_AB');
expect(ua.length === 6 && new Set(ua.map(dk)).size === 5, 'U_A keys/docs');
expect(uab.length === 9 && new Set(uab.map(dk)).size === 8, 'U_AB keys/docs');
expect(sumCurrency(ua,'USD','net')===1500 && sumCurrency(ua,'USD','cost')===920,'U_A USD');
expect(sumCurrency(uab,'USD','net')===1950 && sumCurrency(uab,'USD','cost')===1235,'U_AB USD');
expect(sumCurrency(uab,'EUR','net')===500 && sumCurrency(uab,'EUR','cost')===320,'U_AB EUR');
const weakKey = r => mk([r.client,r.ledger,r.company,r.fy,r.doc,r.item]);
expect(new Set(ua.map(weakKey)).size === 5, 'missing SOURCE collision');
const lostZero = ua.filter(r=>r.id !== 'L04');
expect(sumCurrency(lostZero,'USD','net') === 1500 && compare(ua,lostZero).missing.length===1,'lost zero');
const badMap = [...m1,['ERP_A','A100','C01','SECOND_CHANNEL']];
mustThrow(()=>enrich(slice,badMap), 'mapping gate must reject');
const fanout = selectPersona(enrich(slice,badMap,false),'U_A');
expect(fanout.length===8 && sumCurrency(fanout,'USD','net')===2400
  && sumCurrency(fanout,'USD','cost')===1460,'fanout arithmetic');
mustThrow(()=>controls(fanout),'duplicate fact gate must reject');
const inner = uab.filter(r=>!r.missingChannel);
expect(inner.length===8 && sumCurrency(inner,'EUR','net')===200,'missing mapping inner join');
const compensate = ua.map(r => ({...r,net:r.net+(r.id==='L01'?25:r.id==='L02'?-25:0)}));
const delta = compare(ua,compensate);
expect(sumCurrency(compensate,'USD','net')===1500 && delta.changed.length===2
  && delta.absNetByCurrency.USD===50,'compensation');
const unknown = ua.map(r=>({...r,net:r.id==='L02'?null:r.net}));
mustThrow(()=>controls(unknown),'NULL money must block');
const s2 = ua.map(r=>({...r,snapshot:'S2',net:r.id==='L02'?220:r.net,cost:r.id==='L02'?132:r.cost}));
expect(sumCurrency(s2,'USD','net')===1520 && sumCurrency(s2,'USD','cost')===932,'S2');
expect(compare(ua,s2).changed.length===1,'value change after separate context gate');
console.log('B0/B2/B3, keys, money, missing mapping and independent fault cases: PASS');
console.table(controls(uab));
```

Lưu ý giới hạn của oracle: `compare` chỉ so các trường được viết trong hàm; nó không xác nhận metadata, actual identity, DAC, ngày mốc, connector hoặc phiên bản runtime. Ví dụ S2 ở cuối chỉ minh họa một amount đã đổi; trước khi so số trong nghiệm thu thật, manifest phải phát hiện S1/S2 khác nhau và chặn kết luận “hai kết quả cùng mốc”. Kiểm snapshot trong hồ sơ không được bỏ vì hàm so amount vẫn chạy được.

## 10. Phụ thuộc, triển khai và kiểm lại sau thay đổi

### 10.1. Lineage không chỉ có các mũi tên mang số tiền

Cần biết NET đi từ cột nào, view nào đã lọc POSTED và mapping nào tạo CHANNEL. Đồng thời, dimension/text/hierarchy và permissions entity cũng là dependency của hợp đồng. [Impact and Lineage Analysis](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/9da4892cb0e4427ab80ad8d89e6676b8.html) phân biệt các cách xem quan hệ; khi rà soát thay đổi phải xét dependency phù hợp, không chỉ hình dòng dữ liệu.

Một sơ đồ không hiện object do quyền hoặc giới hạn loại object không chứng minh không có phụ thuộc. Ghi “chưa thấy/chưa xác minh” và chuyển chủ object xác nhận. Không xin quyền raw rộng hơn chỉ để sơ đồ đầy đủ. Với nội dung được phép kiểm, lưu danh sách consumer và phạm vi impact đã được chủ sở hữu xác nhận.

### 10.2. Save, deploy, run và chấp nhận là bốn trạng thái khác nhau

[SAP — Saving and Deploying Objects](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/saving-and-deploying-objects-7c0b560.md) phân biệt định nghĩa design-time với runtime. Save không đủ chứng minh người xem đã dùng thay đổi. Deploy có thể liên quan các object trong lineage, nên thay một object nhỏ vẫn phải xem impact và phiên bản liên quan.

Trong case, quy trình bàn giao được thiết kế như sau, chưa thực hiện trên tenant:

1. Chốt gói định nghĩa V1, mapping M1, nguồn S1, người xác nhận từng hợp đồng.
2. Kiểm cấu trúc và số trên mẫu tổng hợp; liệt kê mọi object phụ thuộc cùng điều kiện chưa xác minh.
3. Nếu được phê duyệt triển khai sandbox, người có quyền thực hiện thay đổi theo quy trình của đơn vị.
4. Ghi trạng thái runtime và phiên bản thực; nếu có flow/persistence, ghi thêm lần nạp được chấp nhận và checkpoint.
5. Thực hiện B0–B5 trên đúng đường đọc được phép, gồm hai persona; phần chưa chạy giữ trạng thái chưa kiểm.
6. Chỉ mở cổng bàn giao khi đủ bằng chứng về số, quyền, ngữ nghĩa và vận hành đã cam kết.

Không coi deploy thành công là đối soát chứng từ thành công. Cũng không giả định một task chain hoàn tất bảo đảm mọi số tiền trong kết quả đúng. Nhật ký task, mốc dữ liệu và bằng chứng nghiệp vụ bổ sung cho nhau, không thay thế nhau.

### 10.3. Chặn công bố và khôi phục có phạm vi

Nếu mapping M2 làm L01/L03 nhân dòng, giữ consumer ở phiên bản được chấp nhận trước đó theo quy trình được duyệt, không phát hành M2. Khi một thay đổi đã có hiệu lực, cần kiểm khả năng phục hồi của đúng loại object và các phụ thuộc. Không có lời hứa “restore một view là quay lại toàn bộ dữ liệu”.

| Đối tượng cần khôi phục | Điều phải xác minh | Điều không được tự suy |
|---|---|---|
| Định nghĩa view/AM | Version và dependency tương thích, trạng thái deploy | Khôi phục định nghĩa cũng hoàn nguyên mapping/bảng/nguồn |
| Mapping M1/M2 | Bản được phê duyệt, thời điểm hiệu lực, người chịu trách nhiệm | Dùng dữ liệu M1 cùng nhãn M2 để báo đã sửa |
| Bảng đích/persisted result | Checkpoint và khả năng tái tạo được phép, ca chạy lại không trùng/mất | Xóa rồi nạp lại luôn an toàn hoặc luôn được quyền làm |
| Workbook/cache/consumer | Bản đang dùng và audience, refresh/thu hồi theo policy | Thu hồi tại nguồn xóa được mọi tệp đã giao |

Nếu runtime chưa xác nhận hoặc dữ liệu còn cũ, biên bản nói rõ chưa công bố phiên bản mới. Không sửa dữ liệu nguồn, đổi người dùng sang tài khoản rộng hoặc tăng dung sai để biến một ca thất bại thành đạt.

## 11. Sản phẩm mẫu: hồ sơ quyết định LAYER-07 đã điền

| Nội dung hồ sơ | Kết quả của bài thiết kế |
|---|---|
| Mục đích | Báo cáo NET/COST/MARGIN kỳ 011/2026 theo company/currency/channel, có truy vết dòng |
| Hợp đồng | S1, M1, schema V1; đủ SOURCE/CLIENT/LEDGER/COMPANY/FY/DOCUMENT/ITEM |
| Phân lớp | Inbound giữ extract; HV chuẩn schema; FV giữ grain và ngoại lệ; AM cung cấp ngữ nghĩa phân tích |
| Cửa nhận dữ liệu | S1 có 14 dòng, 14 khóa; lát nghiệp vụ 10 dòng; không gọi việc chọn phạm vi là mất dữ liệu |
| Cửa làm giàu | M1 duy nhất theo khóa; 10 dòng trước/sau join; L05 còn với MISSING_CHANNEL |
| Cửa người xem | U_A 6 dòng/5 chứng từ; U_AB 9/8; C300 không có trong hai tập kỳ vọng |
| Cửa tiền | U_A USD 1500/920/580, EUR 300/180/120; U_AB USD 1950/1235/715, EUR 500/320/180 |
| Ngoại lệ | Kênh của L05/300 EUR chưa đầy đủ; chấp nhận fact về tiền không đồng nghĩa chấp nhận mọi yêu cầu kênh |
| Quyết định kiến trúc | Dùng đường view trước; chưa thêm checkpoint persistence khi chưa có bằng chứng cần thiết |
| Quyết định công bố | Đề xuất AM là hợp đồng SAC; không expose inbound/HV; CV đối chiếu là nhu cầu riêng phải duyệt |
| Mức bằng chứng hiện có | Tính toán fixture và thiết kế logic; chưa có triển khai, log hay kiểm quyền runtime SAP |
| Trạng thái bàn giao | Đủ để rà soát thiết kế; chưa phải biên bản nghiệm thu sản xuất |

Ba quyết định cần bảo vệ được bằng dữ kiện:

1. **Giữ SOURCE xuyên suốt trước khi hợp nhất.** L01/L06 chứng minh một DOCUMENT/ITEM giống nhau không phải bản sao. Quyết định này bảo toàn khóa dòng và số chứng từ, không chỉ tiền.
2. **Giữ mapping và fact ở grain riêng, kiểm trước/sau join.** M1 thiếu C99 được báo ngoại lệ, M2 có hai dòng cho C01 bị chặn. Cùng một phép cộng đúng không sửa được grain đã bị nhân.
3. **Tách hợp đồng tiêu thụ khỏi vật liệu kỹ thuật.** AM trả lời câu hỏi ngữ nghĩa; raw/HV phục vụ xử lý bởi nhóm tin cậy. Việc cần truy vết được giải bằng evidence được phép, không bằng expose toàn bộ tầng dưới.

Các nhánh quyết định khi dữ kiện thay đổi:

- **Nghiệp vụ bắt buộc mọi dòng có kênh:** L05 làm điều kiện đó chưa đạt; chặn báo cáo kênh đầy đủ dù bộ tiền fact vẫn đối chiếu được.
- **Chưa xác minh effective identity của SAC:** giữ cửa quyền chưa xác minh; oracle U_A/U_AB không thay bằng chứng runtime.
- **Có yêu cầu mốc chốt lịch sử không đổi:** view ảo chưa tự đáp ứng; bổ sung phương án lưu/checkpoint đúng nguồn/tính năng, chi phí và quyền, rồi kiểm lại.
- **Có dòng NET chưa biết hoặc khóa trùng:** chặn bộ tiền được duyệt; không loại dòng lỗi rồi gọi phần còn lại là toàn bộ kỳ.

### 11.1. Gói đầu ra và tiêu chí chấp nhận đầu-cuối

Sản phẩm mẫu là một gói thiết kế có thể đối chiếu: sổ object/owner ở mục 3, fixture S1/M1 ở mục 4, bridge B0–B5 ở mục 8, oracle tự chứa ở mục 9 và hồ sơ quyết định đã điền ở mục 11. Bảng nhóm tiền và tỷ lệ ở mục 7 là đầu ra kỳ vọng của đúng hai persona; danh sách RID và khóa đầy đủ giúp liên kết từng nhóm về chứng từ. Gói không chứa định nghĩa đã deploy hay log thực thi SAP. Bốn điều kiện sau làm rõ cái gì được nhận và cái gì còn phải chặn:

| Đầu vào đã chốt (Given) | Phép kiểm (When) | Đầu ra bắt buộc và quyết định (Then) |
|---|---|---|
| S1/M1/schema V1; hai nguồn cùng checkpoint và danh tính mục tiêu đã được xác nhận khi chạy sandbox | Đối chiếu lần lượt B0–B5, giữ riêng phạm vi nghiệp vụ và persona | B0/B1 = 14 khóa; B2/B3 = 10 khóa; U_A = 6 dòng/5 chứng từ, U_AB = 9/8. Nhóm tiền và tỷ lệ khớp mục 7, từng khóa một lần; chỉ nhận đúng mức bằng chứng đã thu |
| M1 chưa có ERP_A/A100/C99 nhưng hợp đồng cho phép ghi ngoại lệ kênh | Kiểm left join, tập khóa và phân bổ theo kênh | L05/300 EUR còn nguyên tại MISSING_CHANNEL; tiền fact khớp, nhưng điều kiện “mọi dòng có kênh” chưa đạt. Nếu điều kiện ấy bắt buộc thì chưa bàn giao báo cáo kênh đầy đủ |
| Ca riêng thêm mapping thứ hai cho ERP_A/A100/C01 | Kiểm tính duy nhất trước join; nếu đọc biến thể sai thì so B3 và các nhóm tiền | Cổng mapping phải từ chối; biến thể U_AB có 11 dòng, USD 2850/1775 không được công bố. Giữ bằng chứng khóa mapping và thử lại sau thay đổi được chủ phụ trách duyệt |
| Ca riêng L01 tăng 25 USD, L02 giảm 25 USD, cùng khóa và ngữ cảnh | So amount theo khóa, rồi tổng signed và abs delta NET | Hai dòng sai, signed delta 0 nhưng abs delta 50 USD; từ chối nghiệm thu mức dòng dù bảng tổng và tỷ lệ vẫn khớp. Không tăng dung sai hoặc sửa story để che lỗi |

Mỗi hàng là một ca độc lập. Kết quả tính trên fixture chỉ xác nhận tính nhất quán của hồ sơ học tập; cửa quyền, deployment và đường SAC chưa có bằng chứng thực vẫn phải ghi chưa kiểm, không điền runtime PASS từ kết quả oracle.

## 12. Bộ kiểm thử cho đường dữ liệu

Mỗi biến thể dưới đây bắt đầu lại từ S1/M1, không cộng dồn. Cột kỳ vọng là thiết kế kiểm chứng, không log SAP thực.

| Mã | Ca độc lập | Kỳ vọng và cửa quyết định |
|---|---|---|
| T01 | Nhận hai nguồn S1 | 14 dòng; ERP_A 10, ERP_B 4; khóa đầy đủ duy nhất |
| T02 | Chọn FY 2026/011/POSTED | 10 dòng L01–L10; L11–L14 có lý do loại riêng |
| T03 | Chạy M1 trên lát nghiệp vụ | Vẫn 10 khóa một lần; L05 thiếu kênh nhưng còn |
| T04 | Hai persona | U_A L01–L06; U_AB L01–L09; không C300 |
| T05 | Bỏ SOURCE khỏi khóa | Phát hiện L01/L06 bị coi là một khóa; từ chối schema khóa yếu |
| T06 | Thêm mapping thứ hai cho ERP_A/A100/C01 | Cổng mapping trùng thất bại; nếu minh họa join sai, U_A 8 dòng/USD 2400/1460 |
| T07 | Đổi left join thành inner join | U_AB mất L05, còn 8 dòng và EUR 200/140; từ chối bảo toàn fact |
| T08 | Mất L04 | NET không đổi nhưng U_A còn 5 dòng/4 chứng từ; độ phủ không đạt |
| T09 | L01 +25, L02 −25 USD | Tổng khớp; 2 dòng sai và abs delta NET 50 USD; từ chối mức dòng |
| T10 | NET của L02 là NULL | Giữ ngoại lệ số tiền; không công bố bộ tiền đầy đủ |
| T11 | S2 chỉ L02 thành NET/COST 220/132 | Khác checkpoint; U_A USD kỳ vọng mới 1520/932 nếu chủ động so S2 |
| T12 | Lọc bỏ số âm | U_AB mất L03/L09; USD thành NET 2100/COST 1330; không còn cùng hợp đồng |
| T13 | Cộng tỷ lệ từng kênh | Bác bỏ; USD U_A tính từ 580/1500, không cộng ba tỷ lệ |
| T14 | Expose tất cả IN/HV để BI thấy object | Thiết kế chưa đạt tối thiểu hóa hợp đồng/audience; không triển khai theo đề nghị đó |
| T15 | Modeler preview khớp nhưng SAC chưa thử | Chưa đủ cửa người dùng/identity; không ghi quyền runtime đạt |
| T16 | Restore định nghĩa, bản persist vẫn khác mốc | Cửa checkpoint chưa đạt; phải xác minh dữ liệu và dependency trước bàn giao |

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách xử lý đúng phạm vi |
|---|---|---|
| Mỗi lớp là một bảng copy nhưng không có mốc | Thêm checkpoint không quản trị, khó biết dữ liệu nào mới | Chỉ giữ bản lưu khi có yêu cầu và chủ refresh; ghi last accepted/checkpoint |
| Chuẩn hóa xóa SOURCE | Làm va chạm L01/L06 và sai số đếm | Giữ phạm vi khóa theo hợp đồng nguồn xuyên union/fact |
| Mapping không duy nhất nhưng tổng vẫn SUM | Join nhân L01/L03 trước aggregation; U_AB USD thành 2850/1775 thay vì 1950/1235 | Kiểm số lần khớp và uniqueness; chặn mapping thay vì chia tổng |
| Inner join làm báo cáo sạch tên | L05 biến mất cùng 300 EUR | Giữ fact và cờ chất lượng; yêu cầu kênh đầy đủ là cửa riêng |
| Gộp USD/EUR rồi thêm nhãn tiền tệ | Hai đơn vị bị cộng chung, tổng không còn đối chiếu được với chứng từ theo currency | Giữ currency trong nhóm; chuyển đổi phải là hợp đồng khác |
| Đặt tỷ lệ ở từng dòng rồi cộng | Sai grain của phép tính không cộng được | Tính từ tử/mẫu tổng đúng ngữ cảnh và xử lý mẫu 0 |
| Sửa measure ở story để bù lỗi upstream | Consumer trở thành nơi giữ bản vá riêng | Dùng bridge xác định điểm khác đầu tiên; sửa đúng lớp được duyệt |
| Tin tiền tố PUB là ranh giới quyền | Tên không tạo isolation trong space; người có quyền xử lý thô không tự bị giới hạn như viewer | Xác nhận role/actor/DAC/đường tiêu thụ; xem lại spaces nếu cần tách tin cậy |
| Save/deploy thành công được xem là nghiệm thu | Trạng thái kỹ thuật không chứng minh số hoặc quyền | Kiểm runtime version, checkpoint, khóa, tiền và identity riêng |
| Khôi phục view được coi là hoàn nguyên mọi thứ | Mapping/bảng/cached result còn khác phiên bản | Kiểm từng thành phần và dependency, không tự xóa hoặc ghi lại dữ liệu thật |

## Bài thực hành

### Bài 1 — Viết lại hợp đồng lớp

Một đề nghị thiết kế có một view `ALL_SALES` vừa đổi tên cột, gộp hai nguồn, bỏ số âm, ghép text và tính phần trăm. Báo cáo chỉ cần hai tổng. Hãy chia trách nhiệm mà không mặc định tạo năm bảng, xác định hai điểm cần đối chiếu độc lập và ít nhất một quyết định phải hỏi chủ chỉ tiêu.

### Bài 2 — Khóa yếu nhưng tổng đúng

Người thiết kế dùng COMPANY/FY/DOCUMENT/ITEM, báo U_A có 5 khóa dòng và cho rằng nguồn đã gửi lại L01 hoặc L06. Từ fixture, hãy xác định khóa đầy đủ, số dòng/chứng từ đúng và bằng chứng bác bỏ việc khử trùng theo khóa yếu.

### Bài 3 — Mapping vừa thiếu vừa thừa

Xét hai ca riêng. Ca A dùng M1 nhưng đổi sang inner join. Ca B vẫn left join nhưng có mapping thứ hai cho ERP_A/A100/C01. Tính số dòng và bộ tiền bị ảnh hưởng của U_AB; nói rõ lớp cần chịu trách nhiệm và việc không được làm để tổng quay về đúng.

### Bài 4 — Báo cáo tổng khớp sau thay đổi

U_A có NET/COST như chuẩn, đủ khóa, nhưng L01 tăng 25 USD và L02 giảm 25 USD. Hãy tính số dòng sai, signed delta NET và abs delta NET; viết một câu kết luận cho mức tổng và một câu cho mức dòng. Có thể dùng kết luận mức tổng để nghiệm thu toàn bộ sản phẩm không?

### Bài 5 — Chọn hợp đồng công bố

Nhóm ngoài muốn xem dữ liệu qua SQL nên yêu cầu expose tất cả inbound/HV và dùng internal object của AM. Đề xuất phương án giữ mục tiêu đối chiếu với phạm vi tối thiểu; nêu dữ liệu/ngữ nghĩa nào còn cần kiểm riêng và tại sao preview của modeler không đủ chứng minh người xem SAC.

### Bài 6 — Thay đổi phiên bản và khôi phục

Nguồn S2 chỉ đổi L02 thành NET 220, COST 132. Mapping vẫn M1. Một báo cáo hiện nhãn S2 nhưng kết quả U_A USD là 1500/920. Viết ba giả thuyết cần phân biệt bằng bằng chứng, số đúng nếu chấp nhận S2 và các thành phần cần kiểm trước khi tuyên bố đã khôi phục V1/S1.

<details>
<summary>Gợi ý lời giải và lập luận Bài 1–6</summary>

**Bài 1:** dùng hợp đồng inbound giữ nguồn, HV chuẩn schema, fact có grain/khóa và enrichment, AM cho tỷ lệ theo ngữ cảnh. Có thể dùng view thay vì copy bảng. Kiểm trước/sau union và trước/sau join, thêm kiểm khi đổi grain. Hỏi chủ chỉ tiêu về việc loại số âm: fixture quy định âm hợp lệ nên không được tự bỏ. “Chỉ cần hai tổng” không cho phép mất nguồn hoặc bỏ đối chiếu khóa khi sản phẩm cam kết truy vết.

**Bài 2:** khóa cần SOURCE/CLIENT/LEDGER/COMPANY/FY/DOCUMENT/ITEM. L01/L06 khác SOURCE và khác amount, đều hợp lệ. U_A có 6 dòng/6 khóa đầy đủ, 5 chứng từ; khóa yếu chỉ 5 dòng phân biệt và khóa chứng từ yếu chỉ 4. Tổng đúng không làm khóa yếu trở thành hợp lệ. Điều tra bản sao phải dựa khóa nguồn đã xác nhận và batch, không MIN/MAX amount.

**Bài 3:** Ca A mất L05, U_AB còn 8 dòng; EUR 200/140 thay vì 500/320, USD vẫn 1950/1235. Ca B thêm hai bản sao cho L01/L03, U_AB 11 dòng; USD 2850/1775, margin 1075; EUR giữ 500/320. Ca B phải bị cổng mapping trùng chặn trước khi công bố. Chủ enrichment phối hợp chủ mapping sửa điều kiện hoặc dữ liệu đã duyệt; không chia tổng, DISTINCT tiền hay xóa giao dịch hợp lệ.

**Bài 4:** hai dòng sai; delta +25 và −25 nên signed delta bằng 0, abs delta 50 USD. Có thể nói “các tổng kiểm soát nhóm đang khớp với chuẩn trên bộ fixture”, nhưng không nói các dòng đúng. Sản phẩm cam kết truy vết dòng chưa đạt; tổng khớp không thay điều kiện nghiệm thu ở cấp thấp hơn.

**Bài 5:** giữ AM làm hợp đồng phân tích, khảo sát view đối chiếu riêng với cột/grain/người nhận được duyệt và đúng interface hỗ trợ. Không công bố raw/HV hoặc bám vào internal artifact. Kiểm lại tính đúng amount/currency, đủ khóa, checkpoint, danh tính và các khác biệt với ngữ nghĩa AM. Modeler trong space có ngữ cảnh/quyền khác; cần kết quả của đúng persona trên đường SAC, không lấy filter UI làm DAC.

**Bài 6:** có thể còn bản persist cũ, consumer/cache chưa nhận S2, hoặc đường nguồn vẫn đọc S1; nhãn đổi không phân biệt được chúng. Cần manifest/checkpoint tại từng bridge, lần nạp được chấp nhận và truy vấn/danh tính. Nếu cùng S2, U_A USD = 1520/932, margin 588; EUR vẫn 300/180. Muốn tuyên bố về V1/S1 cần xác minh định nghĩa, mapping, dữ liệu/checkpoint, dependency và consumer; restore một định nghĩa không tự hoàn nguyên nguồn hoặc tệp đã lưu.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao inbound, harmonization và reporting không đồng nghĩa ba bảng vật lý?
2. Một dòng sau join có đúng tên kênh có đủ chứng minh join giữ grain không?
3. Khi B0 có 14 dòng nhưng U_AB có 9 dòng, cần bằng chứng nào trước khi kết luận mất dữ liệu?
4. Vì sao phải giữ SOURCE ngay cả khi công ty, năm, chứng từ và dòng đều đã có?
5. Fact view dùng cho AM có bắt buộc được expose riêng cho SQL không?
6. Vì sao các lớp cùng space không tự tạo ranh giới tin cậy giữa modeler và viewer?
7. Đổi định nghĩa hoặc mapping có thể cần kiểm lại những gì ngoài nút Deploy?

<details>
<summary>Gợi ý trả lời tự kiểm tra</summary>

1. Lớp là trách nhiệm; lựa chọn ảo/lưu trữ là trục khác. Bản lưu cần checkpoint, lịch/owner và kiểm vận hành riêng, không tự có vì đặt tên lớp.
2. Không. Một khóa nguồn có thể khớp hai tên đều trông hợp lý; phải kiểm số lần xuất hiện, tập khóa và số tiền. Một nhãn đúng cũng không chứng minh không mất các khóa khác.
3. So hợp đồng lát nghiệp vụ và persona: B2 giữ L01–L10, U_AB loại C300 và giữ L01–L09. Phải giải thích từng dòng bị loại, kiểm trùng/NULL và cùng S1/M1 trước khi so số.
4. L01/L06 thuộc hai nguồn hợp lệ nhưng trùng phần khóa không SOURCE. Bỏ nó làm sai định danh dòng/chứng từ và có thể dẫn tới khử trùng hoặc ghép nhầm.
5. Không. AM và view expose cho OData/SQL là hai hợp đồng; chỉ mở thêm khi có nhu cầu và phê duyệt riêng. Không expose mọi tầng hoặc dùng object nội bộ thay giao diện hỗ trợ.
6. Tên/lớp không cấp hoặc rút quyền. Cần xem quyền hiệu lực, đặc tính DAC ở đúng ranh giới và đường tiêu thụ; modeler raw phải thuộc nhóm tin cậy. Nếu cần isolation thật giữa nhóm xử lý, xem lại spaces/role với quản trị viên.
7. Tập khóa, measure/currency, mapping version, phụ thuộc text/hierarchy/chính sách, checkpoint/persisted result, persona và consumer. Ghi rõ phần chưa thử; không coi restore định nghĩa là restore dữ liệu hoặc thu hồi mọi bản sao.

</details>

## Checklist nghiệm thu bản thiết kế

- [ ] Mỗi đối tượng có trách nhiệm, owner, grain, khóa và consumer cụ thể; không chỉ một tiền tố tên.
- [ ] Logical layer, storage/checkpoint và ranh giới quyền được ghi tách biệt.
- [ ] B0/B1 giữ 14 dòng S1, đủ SOURCE và mọi thành phần khóa của fixture.
- [ ] Bộ lọc nghiệp vụ giữ L01–L10; persona U_A/U_AB có tập khóa kỳ vọng độc lập.
- [ ] M1 được kiểm duy nhất; L05/300 EUR còn nguyên với ngoại lệ thiếu kênh.
- [ ] Trước/sau enrichment cùng grain; ca mapping nhân dòng bị chặn, không sửa bằng SUM DISTINCT.
- [ ] Amount có dấu đi cùng currency; NET/COST/MARGIN và tỷ lệ khớp mục 7.
- [ ] Dòng 0, dòng âm, NULL, thiếu khóa, trùng và bù trừ đều có ca thử riêng.
- [ ] AM là hợp đồng ngữ nghĩa; view expose SQL là hợp đồng riêng nếu được duyệt, không dùng internal artifact.
- [ ] Quyền modeler, persona tiêu thụ và bản dữ liệu lưu/xuất có bằng chứng riêng, không suy từ preview.
- [ ] Version design-time/runtime, mapping và checkpoint có thể liên kết lại; lineage chưa đủ được ghi rõ.
- [ ] Có điều kiện chặn công bố, đầu mối ngoại lệ và phương án khôi phục theo từng thành phần.
- [ ] Tính toán fixture được tách khỏi runtime SAP; chưa chạy thì không ghi runtime PASS hoặc nghiệm thu sản xuất.

## Tổng kết

Phân lớp tốt làm một thay đổi có thể giải thích và một sai lệch có thể khoanh vùng. Bài LAYER-07 cho thấy các lớp chỉ có giá trị khi giữ được khóa nguồn, chứng minh grain sau join, bảo toàn số tiền có đơn vị và công bố đúng hợp đồng. Thêm lớp không phải mục tiêu; giảm chỗ phải đoán khi đọc báo cáo mới là mục tiêu.

## Tài liệu tham khảo

Tài liệu dưới đây là nguồn SAP chính thức cho khả năng sản phẩm; fixture, tên object, bridge, dung sai, chính sách và quy trình nghiệm thu trong bài là thiết kế học tập tự xây dựng. Khi áp dụng cần chọn đúng release, loại space, object và đường tiêu thụ. Các trang Help tương tác không hiện văn bản được đối chiếu qua chỉ mục chính thức hoặc kho SAP-docs công khai; không suy rằng tài liệu đã kiểm chứng một tenant cụ thể.

1. [SAP Learning — Outlining Layers in SAP Datasphere](https://learning.sap.com/courses/exploring-sap-datasphere-1/outlining-layers-in-sap-datasphere_a527da49-b140-427d-a759-e03f6ab3a93b): cách tiếp cận các lớp logic.
2. [SAP Learning — Outlining Objects in SAP Datasphere](https://learning.sap.com/courses/exploring-sap-datasphere-1/outlining-objects-in-sap-datasphere_e433cdfd-d2c9-4b74-86ce-526090925d74): loại object và vai trò trong luồng mô hình.
3. [SAP Learning — Working with Views for Harmonization](https://learning.sap.com/courses/exploring-sap-datasphere-1/working-with-views-for-harmonization_b9a554a9-e55e-49a3-84a5-c1481d0dc58d): chuẩn hóa bằng view và phân biệt persistence.
4. [SAP Learning — Working with Views to Combine Data](https://learning.sap.com/courses/exploring-sap-datasphere-1/working-with-views-for-propagation_e954780f-3b00-4d69-a29a-eecdff6cf192): kết hợp dữ liệu bằng join/union.
5. [SAP Learning — Working with Transformation Flows](https://learning.sap.com/courses/exploring-sap-datasphere-1/working-with-transformation-flows_fa35d108-2f2f-4fcb-b29f-30109e22bd30): xử lý trong nền tảng và ghi đầu ra bảng đích.
6. [SAP Help — Creating a Transformation Flow](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/f7161e6c20204672ac4a6d90c81762e4.html?locale=en-US&version=LATEST): điều kiện nguồn, loại nạp và giới hạn áp dụng.
7. [SAP Learning — Working with Analytic Models](https://learning.sap.com/courses/exploring-sap-datasphere-1/working-with-analytic-models_c7cf24f2-5b59-4fe4-b992-08dc0376f294): lớp ngữ nghĩa và measure trong AM.
8. [SAP Help — Exposing Data For Consumption](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/40ec77ec24f244279a81448969a7e769.html): phân biệt view được expose và analytic model theo client/interface.
9. [SAP — Securing Data with Data Access Controls, kho SAP-docs](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Access-Control/securing-data-with-data-access-controls-a032e51.md): chính sách dòng, space boundary và các cân nhắc bảo vệ/persistence.
10. [SAP Help — Persisting and Monitoring Views](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/9af04c990f294fd28c00f46763dd8b0d.html): bản lưu view, theo dõi và ảnh hưởng thay đổi.
11. [SAP Help — Impact and Lineage Analysis](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/9da4892cb0e4427ab80ad8d89e6676b8.html): quan hệ nguồn/đích, dependency và phạm vi phân tích.
12. [SAP — Saving and Deploying Objects, kho SAP-docs](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/saving-and-deploying-objects-7c0b560.md): phân biệt design-time/runtime, trạng thái triển khai và lineage.
