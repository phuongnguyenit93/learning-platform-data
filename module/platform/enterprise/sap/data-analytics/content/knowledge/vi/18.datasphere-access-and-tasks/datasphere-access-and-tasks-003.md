# Áp dụng quyền dữ liệu vào đối tượng được công bố

> **Trọng tâm bài học:** Áp dụng quyền dữ liệu phải nối được chính sách đã duyệt với đúng object, mapping và đường consumer; có tên DAC hoặc tổng tiền khớp chưa chứng minh đúng tập dòng. **Nguyên tắc cốt lõi:** Chốt cùng data cut, ảnh quyền và audience, rồi so khóa/payload cùng từng currency trước khi tách kết luận fixture, runtime và công bố.

## Mục tiêu học tập

- Thiết kế hợp đồng object–DAC–mapping–consumer với đủ technical ID, grain, ảnh dữ liệu và ảnh quyền.
- Phân biệt quyền mở object, quyền dòng, lựa chọn trường hiển thị và phê duyệt phát hành.
- Lập mapping đủ SYS/CLIENT/COMPANY, giải thích giới hạn DAC qua source/dimension và preview.
- Tính expected độc lập theo persona/P1/P2, kiểm khóa, payload, group key và SourceRows thay vì chỉ total.
- Kiểm chứng dòng ngoài quyền bù tổng, mất dòng 0, payload sai và ảnh quyền cũ bằng ca tổng hợp độc lập.
- Viết hồ sơ PASS/HOLD/UNKNOWN có owner, lịch sử và giới hạn chưa kiểm SAP runtime.

Một bảng cấp quyền đúng chưa bảo vệ được báo cáo nếu quy tắc chưa gắn với đúng đối tượng mà người dùng đọc. Ngược lại, thấy tên một data access control trong sơ đồ cũng chưa chứng minh bộ lọc đang có hiệu lực trên đúng runtime, đúng danh tính và đúng đường tiêu thụ.

Bài thuộc chương **Quyền và tác vụ Datasphere**, module **SAP_DATA_ANALYTICS**. Trọng tâm là nối chính sách đã duyệt với đối tượng công bố, rồi đối chiếu tập chứng từ được phép thay vì chỉ nhìn trạng thái triển khai hoặc tổng tiền. Đây là một mắt xích trong việc xây dựng và kiểm chứng báo cáo, kế hoạch và sản phẩm dữ liệu từ chứng từ SAP, có kiểm tra phân quyền và đối chiếu hệ thống nguồn. Bài không thiết kế lại toàn bộ hệ thống định danh hay thay thế quy trình quản trị quyền của tổ chức.

**Ranh giới thực hành:** Mọi tên người, object, chứng từ, phiên bản và số tiền dưới đây đều là tổng hợp. JavaScript chỉ chạy trên các mảng trong bộ nhớ, không gọi SAP, không gửi request, không tạo tài khoản, không đổi quyền, không publish và không deploy. Các bước giao diện là bản mô tả hồ sơ triển khai để người có thẩm quyền xem xét, không phải yêu cầu thực hiện chúng trên tenant thật. Không dùng dữ liệu cá nhân, token, mật khẩu hoặc một tài khoản khác để thử vượt phạm vi được giao.

## 1. Đối tượng công bố là một hợp đồng, không chỉ là một công tắc

### 1.1 Tách bốn câu hỏi trước khi gắn DAC

Data access control, viết tắt **DAC**, là đối tượng dùng tiêu chí quyền để giới hạn tập dòng. Trong bài này, chính sách đã được chốt trước: mỗi persona chỉ được đọc các dòng thuộc những bộ `system/client/company` được duyệt cho nó. Nhiệm vụ hiện tại là áp dụng và kiểm chứng quy tắc đó ở đúng ranh giới tiêu thụ.

Cần trả lời bốn câu độc lập:

1. **Ai được mở đối tượng?** Quyền đọc object, space và khả năng dùng consumer là điều kiện truy cập kỹ thuật.
2. **Khi đã mở được, người đó được thấy những dòng nào?** Đây là phần lọc dòng của chính sách.
3. **Object nào thực sự đang phục vụ dữ liệu?** Tên hiển thị, bản thiết kế, bản runtime, view nguồn và analytic model không thể dùng thay nhau.
4. **Kết quả được phép rời ranh giới nào?** Xem trực tiếp, phân tích ở space nhận chia sẻ và tiêu thụ bằng công cụ báo cáo cần hồ sơ tương ứng; một tệp xuất ra còn có vòng đời sử dụng riêng.

Không suy ra câu 2 từ câu 1. Cũng không suy ra câu 4 từ việc câu 2 đã đúng trong mô phỏng. Ví dụ, một analyst có quyền mở model nhưng không có dòng quyền phù hợp có thể nhận tập rỗng hợp lệ; một analyst chưa được cấp quyền mở model có thể bị từ chối request. Hai trạng thái đó không có cùng ý nghĩa.

### 1.2 Chọn rõ đường cần chứng nhận

Tài liệu **Exposing Data For Consumption** phân biệt analytic model với view bật `Expose for Consumption`; các loại object có đường tiêu thụ được hỗ trợ khác nhau. Bật công bố không phải thao tác thay thế thiết kế bảo vệ mức dòng. Bài chọn một đường: **analytic model được tiêu thụ bằng SAC live**, với fact nguồn đi qua view được bảo vệ; không coi một kết quả ODBC của view hay một CSV là phép kiểm tương đương cho model đó. [SAP: Exposing Data For Consumption](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/40ec77ec24f244279a81448969a7e769.html)

Hợp đồng của tình huống được đặt tên `PUB03`:

| Thành phần | Giá trị tổng hợp đã chốt |
|---|---|
| Storage | Standard space dùng SAP HANA, không phải file space |
| Nguồn chi tiết | `LAB_JOURNAL_C17`, snapshot `C17` |
| View cần bảo vệ | `V_FACT_SEC`, phiên bản định nghĩa `3` |
| DAC | `DAC_SCOPE`, phiên bản định nghĩa `3` |
| Mapping criteria | `M3`: đủ `SYS`, `CLIENT`, `COMPANY` |
| Nguồn quyền | Projection đã duyệt của chính sách `P1`, sau đó có ca thay đổi độc lập `P2` |
| Model tiêu thụ | `AM_NET`, phiên bản định nghĩa `2` |
| Đường cần kiểm | `SAC_LIVE_LAB`, quan sát tổng hợp, chưa có kết nối thật |
| Phạm vi dữ liệu | Ledger `0L`, ngày hạch toán từ `2026-11-01` đến trước `2026-12-01` |
| Grain chi tiết | Một dòng chứng từ tại snapshot `C17` |
| Grain báo cáo kiểm | `SYS/CLIENT/COMPANY/CURRENCY`, kèm `SourceRows` |
| Audience | Persona tổng hợp được ghi cụ thể trong từng phép kiểm |

Các mã phiên bản là nhãn của lab, không phải ID runtime đã quan sát trong SAP. Hồ sơ thật phải có bằng chứng gắn những giá trị tương ứng với đúng object và lần đọc; không thể tự điền `Deployed` chỉ vì bảng hợp đồng đã đủ ô.

### 1.3 Không dùng bảo vệ trong space như ranh giới duy nhất

SAP lưu ý về ranh giới thực thi của DAC: không được coi việc bảo vệ view trong chính space chứa nó là cách ly tuyệt đối với người có quyền mô hình hóa ở đó. Tài liệu hướng tới dùng view đã được bảo vệ trong đường chia sẻ/tiêu thụ thích hợp, và ghi rõ DAC không được hỗ trợ cho file space. Vì vậy, thiết kế `PUB03` tách người duy trì chính sách, người mô hình hóa và audience tiêu thụ; kiểm quyền object vẫn là một cổng riêng. Đây là cảnh báo thiết kế, không phải hướng dẫn thử vượt DAC. [SAP: Securing Data with Data Access Controls](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Access-Control/securing-data-with-data-access-controls-a032e51.md)

## 2. Gắn quy tắc vào đúng lớp dữ liệu

### 2.1 Bản đồ phụ thuộc phải giải thích được dòng đi đâu

Trong lab, luồng logic được chốt trên giấy như sau:

- `LAB_JOURNAL_C17` cung cấp các cột nguồn và số tiền đã có dấu.
- `V_FACT_BASE` chọn ledger/kỳ nghiệp vụ, giữ đủ khóa và namespace.
- `V_FACT_SEC` nhận dữ liệu chi tiết từ lớp trên và là điểm áp dụng `DAC_SCOPE/M3` được đề xuất.
- `AM_NET` sử dụng fact được bảo vệ để phục vụ audience đã duyệt.
- Bảng kiểm báo cáo nhóm theo namespace và currency; kiểm chi tiết được giữ riêng trong bộ dữ liệu tổng hợp.

Mục đích của `V_FACT_SEC` không phải tạo một tổng tiền mới. Nó phải lọc theo chính sách mà vẫn giữ nguyên payload của những dòng được phép. Một rule sai có thể vừa để thừa dòng vừa làm mất dòng; tổng ròng đôi khi vẫn khớp.

Bản đồ bảo vệ cần ghi **điểm áp dụng**, **nguồn quyền**, **mapping** và **consumer**. Chỉ ghi `AM_NET có dùng DAC_SCOPE` là thiếu: không biết DAC áp trực tiếp vào đâu, có kế thừa từ nguồn nào, phiên bản nào đang có hiệu lực, và đường query có thực sự đi qua đối tượng đó hay không.

### 2.2 Với graphical/SQL view: mapping đủ từng criteria

Quy trình SAP cho view đặt DAC tại output node, chọn control rồi map cột object sang **từng criteria** của DAC. Danh sách cũng phân biệt control áp trực tiếp, đi qua dimension và đi qua source. Định nghĩa phải được triển khai trước khi nghiệm thu runtime; bài chỉ lập bảng mapping và hồ sơ dự kiến. [SAP: Apply a Data Access Control to a Graphical or SQL View](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/8f79fc80d6134a89a03837a205d340cd.html)

Mapping đề xuất của `PUB03`:

| Cột output của `V_FACT_SEC` | Criteria của `DAC_SCOPE` | Bằng chứng ngữ nghĩa cần có |
|---|---|---|
| `SYS` | `SYS` | Cùng miền hệ thống nguồn, không dùng tên tenant như hệ thống nguồn |
| `CLIENT` | `CLIENT` | Cùng client nguồn, giữ chuỗi `100`, `200` |
| `COMPANY` | `COMPANY` | Mã công ty nghiệp vụ, không thay bằng nhãn hoặc mã nhóm công ty |

Cột identifier của permission entity được thiết kế ở DAC. Không tự map `CURRENT_USER` vào cột company và không dùng tên hiển thị của analyst làm định danh. Trong tình huống này, `U_A` là một ký hiệu persona của lab; giá trị thực tế phải do chủ định danh xác nhận cho đường tiêu thụ, không suy từ tên viết tắt.

Mỗi hàng mapping phải được đọc theo **nghĩa** chứ không chỉ theo tên. Nếu `COMPANY` ở output đã bị biến thành nhãn nhóm, một mapping kỹ thuật cùng kiểu chuỗi vẫn có thể sai. Nếu quá trình tổng hợp trước đó đã làm mất `SYS/CLIENT/COMPANY`, không có cơ sở tự gắn một mã đại diện rồi gọi là đủ bảo vệ. Giữ HOLD và xem lại grain của lớp áp dụng.

### 2.3 Nguồn quyền đúng chưa đủ, nhưng là điều kiện bắt buộc

`Single Values` DAC dùng permission entity gắn identifier với criteria; SAP nêu người không có identifier phù hợp sẽ không thấy dòng trong view được bảo vệ. Bài chọn allowlist tường minh, không wildcard. Tập P1/P2 được giả định đã có phê duyệt; bài không tạo quyền mới từ kết quả query. [SAP: Create a Single Values Data Access Control](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Access-Control/create-a-single-values-data-access-control-5246328.md)

Nên lưu hai loại thông tin riêng:

- **Hồ sơ quyết định quyền:** Ai phê duyệt, phạm vi nào, hiệu lực nào, khi nào thu hồi và lý do. Chỉ người được giao mới xem phần có danh tính thật.
- **Projection dùng thực thi:** Identifier/criteria theo schema và dạng control được hỗ trợ, liên kết được tới hồ sơ đã duyệt.

Một ID chính sách không tự chứng minh projection chứa đúng dòng. Ngược lại, projection có đúng sáu dòng cũng chưa chứng minh chúng được duyệt cho audience của model. Trong lab, cả hai được cho như dữ kiện; ngoài lab phải đọc đúng bằng chứng được phép.

### 2.4 Dimension có DAC không tự thay thế kiểm fact

Với association fact–dimension, tài liệu SAP có tùy chọn `Apply Dimension Data Access Controls to Fact` để đưa control của dimension áp vào fact. Mapping association phải phủ đủ khóa dimension. Do đó không được lấy việc một nhãn dimension không hiện ra làm bằng chứng các số đo fact đã được lọc đúng. `PUB03` chọn kiểm tại view fact được bảo vệ; một phương án dùng kế thừa qua dimension phải có thiết kế và readback riêng. [SAP: Create an Association to Define a Semantic Relationship Between Entities](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/create-an-association-to-define-a-semantic-relationship-between-entities-66c6998.md)

Không dùng mẹo ẩn cột, đổi text hoặc xóa nhãn khỏi biểu đồ để thay thế quyền dòng. Nếu fact thuộc công ty không được phép mà vẫn góp vào số đo, hợp đồng đã sai dù tên công ty bị trống. Khi đánh giá mô phỏng, giữ khóa nguồn và số dòng đóng góp để phát hiện lỗi này trước khi xem chart.

Sơ đồ dưới là chuỗi cổng thiết kế và kiểm fixture, không phải xác nhận đã thực hiện thao tác SAP. Thiếu bằng chứng không được giải bằng cách thử account rộng hơn hay đổi đối tượng tiêu thụ.

```mermaid
flowchart TD
    A["Chốt object route và audience PUB03"] --> B["Liên kết quyết định quyền với projection P1 hoặc P2"]
    B --> C["Giữ đủ criteria và đọc mapping M3"]
    C --> D{"Đúng lineage định nghĩa và ảnh dữ liệu?"}
    D -- Chưa rõ --> H["UNKNOWN hoặc HOLD và giao owner xác minh"]
    D -- Đúng --> E["Dựng expected độc lập theo persona"]
    E --> F{"Trạng thái và coverage đúng hợp đồng?"}
    F -- Chưa --> H
    F -- Có --> G["So khóa multiplicity và payload chi tiết"]
    G --> I["So group key SourceRows và tổng từng currency"]
    I --> J{"Mọi cổng dữ liệu đều đạt?"}
    J -- Không --> K["HOLD sai khác và giữ bằng chứng riêng"]
    J -- Có --> L["PASS riêng logic fixture cùng P1 hoặc P2"]
    K --> M["Giữ cổng công bố tới khi đủ runtime và quyền"]
    L --> M
    H --> M
```

## 3. Chốt định nghĩa, runtime, dữ liệu và chính sách theo cùng lần đọc

### 3.1 Một chuỗi phiên bản có bốn lớp

Quyền hiệu lực trên một sản phẩm không chỉ phụ thuộc phiên bản Markdown mô tả nó. Với `PUB03`, mỗi biên bản cần nêu:

1. **Định nghĩa object:** `V_FACT_SEC@3`, `DAC_SCOPE@3`, `AM_NET@2` và mapping `M3`.
2. **Ảnh quyền:** P1 hoặc P2, cùng thời điểm/phiên bản projection đã được chủ quyền xác nhận.
3. **Ảnh dữ liệu:** C17, ledger/kỳ đã chốt; không lấy bản nguồn mới nhất làm chuẩn cho một output cũ.
4. **Lần quan sát consumer:** Persona, route, tham số, trạng thái hoàn tất và mức bao phủ.

Định nghĩa DAC không nhất thiết đổi khi dữ liệu permission entity đổi. Vì vậy không kết luận P2 chưa có hiệu lực chỉ từ việc số phiên bản DAC vẫn là `3`; cũng không kết luận P2 đã có hiệu lực chỉ từ việc nhãn file permission đã đổi. Phải có bằng chứng của đúng ảnh quyền và phép đọc hiện tại. Cách liên kết cụ thể còn phụ thuộc đường dữ liệu và quy trình của tổ chức.

### 3.2 Save không phải Deploy

SAP phân biệt repository design-time với runtime; triển khai còn xét các phụ thuộc trong lineage. Một ảnh chụp bản thiết kế có mapping M3 không xác nhận consumer đang dùng M3. Đặc tả triển khai phải được chủ môi trường phê duyệt và đối chiếu trạng thái của các object liên quan. Bài không thực hiện thao tác đó. [SAP: Saving and Deploying Objects](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/saving-and-deploying-objects-7c0b560.md)

Trong biên bản, dùng các trạng thái tách biệt:

| Cổng | Khi nào có thể ghi đạt trong bài | Điều chưa được suy ra |
|---|---|---|
| Thiết kế | Bảng mapping và hợp đồng có căn cứ | Không phải đã triển khai |
| Oracle | Mảng tổng hợp qua hết assertions | Không phải runtime SAP đúng |
| Dữ liệu quan sát | Readback được phép khớp expected cùng ngữ cảnh | Chưa đủ nếu không xác minh identity/coverage |
| Chính sách | Ảnh quyền và phạm vi đã được người có thẩm quyền xác nhận | Không tự cấp quyền từ output |
| Công bố | Đủ mọi cổng cần thiết và đúng người quyết định | Bài học không tự phê duyệt phát hành |

Trong bài, chỉ hai hàng đầu có bằng chứng được thực hiện cục bộ. Các hàng còn lại được mô tả như điều kiện nghiệm thu thật và phải giữ `NOT_EXECUTED` hoặc `UNKNOWN` nếu chưa có quan sát.

### 3.3 Persistence là một phụ thuộc cần đánh giá, không phải lý do bỏ bảo vệ

Vị trí đặt DAC có thể ảnh hưởng khả năng persistence. Tài liệu SAP phân biệt view tự có DAC với view tiêu thụ một view đã có DAC, và nêu thay đổi DAC có thể làm thay đổi persistence ở lớp phía trên. Trước kế hoạch triển khai phải xác nhận trạng thái/phụ thuộc liên quan; không đổi chỗ control chỉ để giữ một lịch refresh mà chưa đánh giá lại audience và dữ liệu. [SAP: Persisted Views and Data Access Control](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/persisted-views-and-data-access-control-7a4a983.md)

Trong `PUB03` không có bảng persistence thật. Một báo cáo nhận dữ liệu cũ sau thu hồi quyền là tín hiệu cần người có quyền điều tra đúng ảnh quyền, cache/ảnh kết quả và đường phục vụ, không được tự khẳng định lỗi nằm ở DAC hay tự mở rộng quyền để xem thêm.

## 4. Fixture: quyền phải đúng ở cấp khóa, không chỉ ở tổng tiền

### 4.1 Grain, khóa và tiền tệ

Khóa fact gồm bảy trường:

`SYS + CLIENT + LEDGER + COMPANY + YEAR + DOCUMENT + ITEM`.

Mã giữ dạng chuỗi, bao gồm số 0 đầu. `id` F01–F14 chỉ là nhãn để đọc bài, không thay khóa nghiệp vụ. `SIGNED_MINOR` là số nguyên có dấu theo đơn vị minor đã chốt: VND scale 0, USD scale 2. USD `12345` minor nghĩa là `123,45 USD`, không phải `12.345 USD`. Không cộng VND với USD.

`CENTER` là thuộc tính payload cần bảo toàn; nó không nằm trong tiêu chí quyền của lab. Người được đọc một dòng vẫn phải nhận đúng center, posting date, currency và amount của dòng đó. Một bộ lọc quyền đúng không chữa được mapping measure sai.

### 4.2 Dữ liệu nguồn tổng hợp C17

Mọi dòng có `YEAR=2026`. `CLIENT`, `DOCUMENT`, `ITEM` đều là chuỗi; dấu trừ là tác động kinh tế đã có ở nguồn.

| id | SYS | CLIENT | LEDGER | COMPANY | DOCUMENT | ITEM | POSTING_DATE | CURRENCY | SIGNED_MINOR | CENTER |
|---|---|---|---|---|---|---|---|---|---|---|
| F01 | S4A | 100 | 0L | VN10 | 000001 | 001 | 2026-11-03 | VND | 1200000 | A |
| F02 | S4A | 100 | 0L | VN10 | 000001 | 002 | 2026-11-03 | VND | -200000 | A |
| F03 | S4A | 100 | 0L | VN10 | 000002 | 001 | 2026-11-04 | VND | 0 | B |
| F04 | S4A | 100 | 0L | VN10 | 000003 | 001 | 2026-11-05 | USD | 12345 | B |
| F05 | S4A | 100 | 0L | VN10 | 000004 | 001 | 2026-11-06 | USD | -345 | B |
| F06 | S4A | 100 | 0L | VN20 | 000005 | 001 | 2026-11-07 | VND | 700000 | C |
| F07 | S4A | 100 | 0L | VN20 | 000006 | 001 | 2026-11-08 | VND | -100000 | C |
| F08 | S4A | 100 | 0L | VN20 | 000007 | 001 | 2026-11-09 | USD | 2000 | D |
| F09 | S4A | 200 | 0L | VN10 | 000001 | 001 | 2026-11-03 | VND | 400000 | A |
| F10 | S4B | 100 | 0L | VN10 | 000001 | 001 | 2026-11-03 | VND | 500000 | A |
| F11 | S4A | 100 | 0L | TH10 | 000008 | 001 | 2026-11-10 | VND | 250000 | E |
| F12 | S4A | 100 | 0L | TH10 | 000009 | 001 | 2026-11-10 | VND | -250000 | E |
| F13 | S4A | 100 | 0L | VN10 | 000010 | 001 | 2026-12-01 | VND | 300000 | A |
| F14 | S4A | 100 | 2L | VN10 | 000011 | 001 | 2026-11-12 | VND | 900000 | A |

Bộ lọc sản phẩm giữ F01–F12. F13 ngoài tháng, F14 ngoài ledger. Lọc nghiệp vụ này **không phải** quyền công ty: trong 12 dòng còn lại vẫn có các namespace và công ty mà một persona không được đọc.

Tính độc lập các nhóm trước khi gắn quyền:

| SYS/CLIENT/COMPANY | Currency | Số dòng | Tổng minor |
|---|---|---|---|
| S4A/100/VN10 | VND | 3 | 1000000 |
| S4A/100/VN10 | USD | 2 | 12000 |
| S4A/100/VN20 | VND | 2 | 600000 |
| S4A/100/VN20 | USD | 1 | 2000 |
| S4A/200/VN10 | VND | 1 | 400000 |
| S4B/100/VN10 | VND | 1 | 500000 |
| S4A/100/TH10 | VND | 2 | 0 |

Toàn tập sản phẩm có 12 khóa, VND `2500000` và USD `14000` minor. Hai dòng TH10 bù nhau về tiền nhưng vẫn là hai dòng. Không được loại nhóm net 0 khi đang kiểm coverage quyền.

### 4.3 Projection quyền P1 đã được duyệt

Không có user thật nào trong bảng này. `U_NONE` là persona có quyền mở object nhưng không có dòng allowlist. `U_BLOCK` là persona mà hợp đồng yêu cầu request bị từ chối vì không có quyền mở object. `U_UNKNOWN` chưa có ngữ cảnh được xác nhận, không phải người dùng đã được kết luận không có quyền.

| Grant | USER_LAB | SYS | CLIENT | COMPANY |
|---|---|---|---|---|
| G01 | U_A | S4A | 100 | VN10 |
| G02 | U_B | S4A | 100 | VN20 |
| G03 | U_AB | S4A | 100 | VN10 |
| G04 | U_AB | S4A | 100 | VN20 |
| G05 | U_CLIENT | S4A | 200 | VN10 |
| G06 | U_EXT | S4B | 100 | VN10 |

Phép chọn của lab là: một dòng được giữ khi có ít nhất một grant **cùng persona và cùng bộ ba criteria**. Việc dùng `some` trong mã để biểu đạt sự tồn tại chỉ là oracle của tình huống, không phải API hay mô tả toàn bộ bộ máy DAC SAP. Không nhân fact theo số grant. Bảng grant có bản sao phải được báo để người duy trì chính sách sửa; không dùng bản sao để tạo nhiều lần cùng một chứng từ.

Expected của P1 được chốt độc lập bằng nhãn dòng:

| Persona | Expected id | Số fact | Số nhóm báo cáo | VND minor | USD minor |
|---|---|---|---|---|---|
| U_A | F01–F05 | 5 | 2 | 1000000 | 12000 |
| U_B | F06–F08 | 3 | 2 | 600000 | 2000 |
| U_AB | F01–F08 | 8 | 4 | 1600000 | 14000 |
| U_CLIENT | F09 | 1 | 1 | 400000 | Không có nhóm USD |
| U_EXT | F10 | 1 | 1 | 500000 | Không có nhóm USD |
| U_NONE | Không có | 0 | 0 | Không có nhóm | Không có nhóm |

Không đổi “không có nhóm” thành một giao dịch amount 0. F03 là một dòng thật có số tiền 0; `U_NONE` không có dòng nào. Một lỗi request cũng không phải bảng rỗng hợp lệ.

### 4.4 P2: thu hồi một phạm vi, không sửa lịch sử P1

P2 chỉ bỏ grant G04 của `U_AB` đối với S4A/100/VN20. Nguồn C17, định nghĩa view/model và mapping M3 không đổi trong lab. Expected P2 của `U_AB` chỉ còn F01–F05, 5 khóa, VND `1000000`, USD `12000` minor. Các persona khác giữ expected P1.

Đây là ca kiểm độc lập sau thay đổi được giả định đã được duyệt. Không xóa biên bản P1, không gọi output 8 dòng trước đó là sai cho P1. Nó chỉ sai nếu được trình bày như output hiện tại của P2. Nếu không xác minh được ảnh quyền quan sát là P1 hay P2, kết luận `UNKNOWN_CONTEXT`, chưa đủ cơ sở chứng nhận.

## 5. Thiết kế bộ kiểm trước khi nhìn một màn hình xanh

### 5.1 Ba cổng dữ liệu và một cổng ngữ cảnh

Một phép kiểm hoàn chỉnh của lab làm theo thứ tự:

1. **Ngữ cảnh:** Đúng object, route, data cut, policy revision, identity đã biết và mapping? Chưa rõ thì dừng ở UNKNOWN, không dùng số tiền để đoán.
2. **Trạng thái:** Request hoàn tất, bao phủ toàn scope? Từ chối đúng dự kiến khác lỗi truy vấn; partial page không phải toàn tập.
3. **Khóa và payload:** Khóa không thiếu/trùng, tập hai phía đúng, posting date/currency/amount/center giữ nguyên.
4. **Tổng/nhóm:** Tính riêng mỗi currency; ở lớp báo cáo còn kiểm group key và `SourceRows`.

Tổng là cổng bổ sung. Hai lỗi có thể triệt tiêu nhau hoặc không có tác động tiền. Ba phản ví dụ quan trọng:

- Thêm F11/F12 vào output U_A: số dòng tăng từ 5 lên 7, tổng VND/USD vẫn đúng U_A. Tập khóa và phạm vi mới phát hiện thừa.
- Bỏ F03 khỏi output U_A: 4 dòng, tiền vẫn đúng. Kiểm hiện diện khóa phát hiện thiếu.
- Giảm F01 đi `100000`, tăng F02 lên `100000`: vẫn 5 dòng và tổng tiền đúng nhưng hai payload sai. So count hay total đều không đủ.

Không diễn giải bộ ba này như lỗi chắc chắn xảy ra ở SAP. Chúng là các candidate tổng hợp để chứng minh bộ nghiệm thu không mù với những loại sai lệch đó.

### 5.2 Lớp tổng hợp không thay thế lớp chi tiết

Với U_A, hai nhóm expected là:

| SYS | CLIENT | COMPANY | CURRENCY | NetMinor | SourceRows |
|---|---|---|---|---|---|
| S4A | 100 | VN10 | VND | 1000000 | 3 |
| S4A | 100 | VN10 | USD | 12000 | 2 |

Với U_AB/P1, thêm hai nhóm VN20: VND `600000`, SourceRows `2`; USD `2000`, SourceRows `1`.

Một báo cáo không hiển thị khóa dòng cần hợp đồng group key riêng. `SourceRows` chỉ là số đóng góp của fixture, không phải metric SAP mặc định; nó giúp phát hiện mất F03 ở một nhóm dù amount không đổi. Nếu chỉ có ảnh chart không có dữ kiện dòng hoặc số đóng góp, cần ghi giới hạn coverage thay vì nói đã kiểm đủ toàn bộ chứng từ.

Nhóm TH10 có net 0 nhưng SourceRows 2 vẫn là nhóm thừa trong ca có lỗi. Ẩn nhóm đó khi trình bày có thể làm hai tổng trông bình thường; nó không sửa tập dữ liệu đã trả về. Vì vậy hồ sơ quyền phải kiểm ở điểm dữ liệu được consumer nhận, không chỉ trạng thái ẩn/hiện của một nhãn chart.

### 5.3 Oracle trong bộ nhớ

Mã dưới tự chứa. `raw` và `expectedRows` được nhập riêng; danh sách expected theo persona không được tính bằng chính predicate đang kiểm. Các nhãn trạng thái là của lab, không phải mã lỗi SAP. Hàm `simulate` chỉ tạo một candidate từ dữ kiện tổng hợp. `assess` không đọc tenant hay kiểm chứng metadata SAP thật.

```javascript
// PUB03: SYNTHETIC, IN_MEMORY, NO_NETWORK, NO_SAP_RUNTIME.
const eq = (a,b,m) => { if (JSON.stringify(a)!==JSON.stringify(b)) throw Error(m); };
const ok = (v,m) => { if (!v) throw Error(m); };
const clone = x => JSON.parse(JSON.stringify(x));
const make = (id,sys,client,ledger,company,document,item,date,ccy,n,center) =>
  ({id,sys,client,ledger,company,year:'2026',document,item,date,ccy,n:String(n),center});
const raw = [
 make('F01','S4A','100','0L','VN10','000001','001','2026-11-03','VND',1200000,'A'),
 make('F02','S4A','100','0L','VN10','000001','002','2026-11-03','VND',-200000,'A'),
 make('F03','S4A','100','0L','VN10','000002','001','2026-11-04','VND',0,'B'),
 make('F04','S4A','100','0L','VN10','000003','001','2026-11-05','USD',12345,'B'),
 make('F05','S4A','100','0L','VN10','000004','001','2026-11-06','USD',-345,'B'),
 make('F06','S4A','100','0L','VN20','000005','001','2026-11-07','VND',700000,'C'),
 make('F07','S4A','100','0L','VN20','000006','001','2026-11-08','VND',-100000,'C'),
 make('F08','S4A','100','0L','VN20','000007','001','2026-11-09','USD',2000,'D'),
 make('F09','S4A','200','0L','VN10','000001','001','2026-11-03','VND',400000,'A'),
 make('F10','S4B','100','0L','VN10','000001','001','2026-11-03','VND',500000,'A'),
 make('F11','S4A','100','0L','TH10','000008','001','2026-11-10','VND',250000,'E'),
 make('F12','S4A','100','0L','TH10','000009','001','2026-11-10','VND',-250000,'E'),
 make('F13','S4A','100','0L','VN10','000010','001','2026-12-01','VND',300000,'A'),
 make('F14','S4A','100','2L','VN10','000011','001','2026-11-12','VND',900000,'A')
];
// Expected is entered independently, not produced by simulate().
const expectedRows = [
 make('F01','S4A','100','0L','VN10','000001','001','2026-11-03','VND',1200000,'A'),
 make('F02','S4A','100','0L','VN10','000001','002','2026-11-03','VND',-200000,'A'),
 make('F03','S4A','100','0L','VN10','000002','001','2026-11-04','VND',0,'B'),
 make('F04','S4A','100','0L','VN10','000003','001','2026-11-05','USD',12345,'B'),
 make('F05','S4A','100','0L','VN10','000004','001','2026-11-06','USD',-345,'B'),
 make('F06','S4A','100','0L','VN20','000005','001','2026-11-07','VND',700000,'C'),
 make('F07','S4A','100','0L','VN20','000006','001','2026-11-08','VND',-100000,'C'),
 make('F08','S4A','100','0L','VN20','000007','001','2026-11-09','USD',2000,'D'),
 make('F09','S4A','200','0L','VN10','000001','001','2026-11-03','VND',400000,'A'),
 make('F10','S4B','100','0L','VN10','000001','001','2026-11-03','VND',500000,'A'),
 make('F11','S4A','100','0L','TH10','000008','001','2026-11-10','VND',250000,'E'),
 make('F12','S4A','100','0L','TH10','000009','001','2026-11-10','VND',-250000,'E')
];
const K = ['sys','client','ledger','company','year','document','item'];
const P = ['date','ccy','n','center'];
const key = r => JSON.stringify(K.map(k=>r[k]));
const scope = r => JSON.stringify([r.sys,r.client,r.company]);
const text = s => typeof s==='string' && s.length>0 && !/[\s*]/.test(s);
function validRows(rows) {
 ok(Array.isArray(rows),'ROWS_REQUIRED');
 const seen = new Set();
 for (const r of rows) {
  ok(K.every(k=>text(r[k])),'INVALID_KEY');
  ok(/^\d{4}-\d{2}-\d{2}$/.test(r.date) &&
    new Date(r.date+'T00:00:00Z').toISOString().slice(0,10)===r.date,'INVALID_DATE');
  ok(['VND','USD'].includes(r.ccy),'INVALID_CURRENCY');
  ok(typeof r.n==='string' && /^-?(0|[1-9]\d*)$/.test(r.n),'INVALID_AMOUNT');
  ok(text(r.center),'INVALID_CENTER');
  ok(!seen.has(key(r)),'DUPLICATE_KEY'); seen.add(key(r));
 }
 return rows;
}
function selected(rows) {
 validRows(rows);
 return rows.filter(r=>r.ledger==='0L' && r.date>='2026-11-01' && r.date<'2026-12-01');
}
const grantsP1 = [
 ['G01','U_A','S4A','100','VN10'], ['G02','U_B','S4A','100','VN20'],
 ['G03','U_AB','S4A','100','VN10'], ['G04','U_AB','S4A','100','VN20'],
 ['G05','U_CLIENT','S4A','200','VN10'], ['G06','U_EXT','S4B','100','VN10']
].map(([grant,user,sys,client,company])=>({grant,user,sys,client,company}));
const policies = {P1:grantsP1, P2:grantsP1.filter(g=>g.grant!=='G04')};
function validGrants(rows) {
 const seen = new Set();
 for (const g of rows) {
  ok(['grant','user','sys','client','company'].every(k=>text(g[k])),'INVALID_GRANT');
  const k=JSON.stringify([g.user,g.sys,g.client,g.company]);
  ok(!seen.has(k),'DUPLICATE_GRANT'); seen.add(k);
 }
 return rows;
}
Object.values(policies).forEach(validGrants);
validRows(expectedRows);
const known = new Set(['U_A','U_B','U_AB','U_CLIENT','U_EXT','U_NONE','U_BLOCK']);
const idsP1 = {
 U_A:['F01','F02','F03','F04','F05'], U_B:['F06','F07','F08'],
 U_AB:['F01','F02','F03','F04','F05','F06','F07','F08'],
 U_CLIENT:['F09'], U_EXT:['F10'], U_NONE:[], U_BLOCK:[]
};
const idsP2={...idsP1,U_AB:['F01','F02','F03','F04','F05']};
const idsByPolicy={P1:idsP1,P2:idsP2};
function expected(user,policy) {
 const ids=idsByPolicy[policy][user];
 return expectedRows.filter(r=>ids.includes(r.id));
}
function simulate(user,policy) {
 const gs=policies[policy]; validGrants(gs);
 return selected(raw).filter(r=>gs.some(g=>g.user===user && scope(g)===scope(r)));
}
function totals(rows) {
 const t=new Map();
 for (const r of rows) t.set(r.ccy,(t.get(r.ccy)||0n)+BigInt(r.n));
 return Object.fromEntries([...t].sort().map(([c,n])=>[c,n.toString()]));
}
function groups(rows) {
 validRows(rows);
 const m=new Map();
 for (const r of rows) {
  const k=JSON.stringify([r.sys,r.client,r.company,r.ccy]);
  const g=m.get(k)||{k,n:0n,sourceRows:0};
  g.n+=BigInt(r.n); g.sourceRows++; m.set(k,g);
 }
 return [...m.values()].sort((a,b)=>a.k.localeCompare(b.k))
  .map(g=>({k:g.k,n:g.n.toString(),sourceRows:g.sourceRows}));
}
function diff(actual,exp) {
 validRows(actual); validRows(exp);
 const a=new Map(actual.map(r=>[key(r),r]));
 const e=new Map(exp.map(r=>[key(r),r]));
 return {
  missing:[...e.keys()].filter(k=>!a.has(k)).length,
  extra:[...a.keys()].filter(k=>!e.has(k)).length,
  changed:[...e.keys()].filter(k=>a.has(k)&&P.some(p=>a.get(k)[p]!==e.get(k)[p])).length
 };
}
const contract = {
 object:'AM_NET',runtime:'V_FACT_SEC@3|DAC_SCOPE@3|AM_NET@2',mapping:'M3',
 cut:'C17',route:'SAC_LIVE_LAB',scope:'0L/2026-11',evidence:'SYNTHETIC_ONLY'
};
function context(user,policy='P1') {
 return {...contract,user,policy,observedPolicy:policy,canOpen:user!=='U_BLOCK'};
}
const complete=rows=>({state:'COMPLETE',coverage:'COMPLETE',rows});
function assess(ctx,res) {
 if (!ctx || !known.has(ctx.user) || !policies[ctx.policy] ||
     Object.entries(contract).some(([k,v])=>ctx[k]!==v) ||
     ctx.observedPolicy!==ctx.policy || ctx.canOpen!==(ctx.user!=='U_BLOCK'))
  return {decision:'UNKNOWN_CONTEXT'};
 if (!ctx.canOpen) {
  return {decision:res?.state==='SYN_DENIED' && Array.isArray(res.rows) && res.rows.length===0
    ?'PASS_EXPECTED_DENIAL_FIXTURE':'HOLD_RESPONSE'};
 }
 if (!res || res.state!=='COMPLETE' || res.coverage!=='COMPLETE')
  return {decision:'HOLD_RESPONSE'};
 let d;
 try { d=diff(res.rows,expected(ctx.user,ctx.policy)); }
 catch { return {decision:'HOLD_STRUCTURE'}; }
 return {...d,decision:Object.values(d).every(n=>n===0)?'PASS_FIXTURE':'HOLD_DATA',
   rows:res.rows.length,totals:totals(res.rows)};
}
function throws(fn,msg) { let caught=false; try {fn();} catch {caught=true;} ok(caught,msg); }
const get=id=>clone(expectedRows.find(r=>r.id===id));
const base=simulate('U_A','P1');
eq(selected(raw).length,12,'SOURCE_SCOPE');
eq(totals(selected(raw)),{USD:'14000',VND:'2500000'},'ALL_TOTAL');
for (const user of ['U_A','U_B','U_AB','U_CLIENT','U_EXT','U_NONE']) {
 const a=simulate(user,'P1');
 eq(assess(context(user),complete(a)).decision,'PASS_FIXTURE','BASE_'+user);
 eq(a.map(r=>r.id).sort(),idsP1[user].slice().sort(),'EXPECTED_IDS_'+user);
}
eq(totals(base),{USD:'12000',VND:'1000000'},'A_TOTAL');
eq(groups(base).map(g=>[JSON.parse(g.k)[3],g.n,g.sourceRows]),
 [['USD','12000',2],['VND','1000000',3]],'A_GROUPS');
eq(groups(simulate('U_AB','P1')).length,4,'AB_GROUPS');
const tests=[];
function test(name,ctx,rows,decision) {
 const r=assess(ctx,complete(rows)); eq(r.decision,decision,name); tests.push([name,r]); return r;
}
const leak=[...clone(base),get('F11'),get('F12')];
let r=test('F_LEAK_NET_ZERO',context('U_A'),leak,'HOLD_DATA');
eq([r.missing,r.extra,r.changed],[0,2,0],'F_COUNTS');
eq(totals(leak),totals(base),'F_SAME_TOTAL');
eq(groups(leak).length,3,'F_ZERO_GROUP_STILL_PRESENT');
r=test('G_LOST_ZERO',context('U_A'),base.filter(x=>x.id!=='F03'),'HOLD_DATA');
eq([r.missing,r.extra,r.changed],[1,0,0],'G_COUNTS');
const changed=clone(base); changed.find(x=>x.id==='F01').n='1100000';
changed.find(x=>x.id==='F02').n='-100000';
r=test('H_COMPENSATING_PAYLOAD',context('U_A'),changed,'HOLD_DATA');
eq([r.missing,r.extra,r.changed],[0,0,2],'H_COUNTS');
eq(totals(changed),totals(base),'H_SAME_TOTAL');
test('I_DUPLICATE_ZERO',context('U_A'),[...base,get('F03')],'HOLD_STRUCTURE');
test('J_WRONG_NAMESPACE',context('U_A'),[...base.filter(x=>x.id!=='F01'),get('F10')],'HOLD_DATA');
eq(assess({...context('U_AB','P2'),observedPolicy:'P1'},complete(simulate('U_AB','P1')))
 .decision,'UNKNOWN_CONTEXT','K_STALE_CONTEXT');
r=test('K_RELABEL_OLD_ROWS',context('U_AB','P2'),simulate('U_AB','P1'),'HOLD_DATA');
eq(r.extra,3,'K_EXTRA');
test('L_P2_CORRECT',context('U_AB','P2'),simulate('U_AB','P2'),'PASS_FIXTURE');
eq(assess(context('U_BLOCK'),{state:'SYN_DENIED',rows:[]}).decision,
 'PASS_EXPECTED_DENIAL_FIXTURE','EXPECTED_DENIAL');
eq(assess(context('U_BLOCK'),complete([])).decision,'HOLD_RESPONSE','EMPTY_NOT_DENIAL');
eq(assess(context('U_NONE'),{state:'ERROR',rows:[]}).decision,'HOLD_RESPONSE','ERROR_NOT_EMPTY');
eq(assess(context('U_NONE'),{...complete([]),coverage:'PARTIAL'}).decision,
 'HOLD_RESPONSE','PARTIAL_NOT_COMPLETE');
eq(assess(context('U_UNKNOWN'),complete([])).decision,'UNKNOWN_CONTEXT','UNKNOWN_PERSONA');
eq(assess({...context('U_A'),cut:'C18'},complete(base)).decision,'UNKNOWN_CONTEXT','WRONG_CUT');
eq(assess({...context('U_A'),route:'OTHER_ROUTE'},complete(base)).decision,
 'UNKNOWN_CONTEXT','WRONG_ROUTE');
test('REORDER',context('U_A'),clone(base).reverse(),'PASS_FIXTURE');
const bad=clone(base); bad[0].company=null;
test('NULL_KEY',context('U_A'),bad,'HOLD_STRUCTURE');
throws(()=>validRows([...expectedRows,expectedRows[0]]),'EXPECTED_DUPLICATE_REJECT');
throws(()=>validGrants([...grantsP1,grantsP1[0]]),'GRANT_DUPLICATE_REJECT');
throws(()=>validGrants([{...grantsP1[0],company:'*'}]),'WILDCARD_NOT_IN_LAB_CONTRACT');
const outOfScope=[...base,clone(raw.find(x=>x.id==='F13'))];
test('OUTSIDE_PERIOD',context('U_A'),outOfScope,'HOLD_DATA');
console.log('BASE source=12; U_A=5; U_AB_P1=8; U_AB_P2=5; U_NONE=0');
console.log('U_A minor',JSON.stringify(totals(base)));
console.log('COUNTEREXAMPLES',JSON.stringify(tests));
console.log('ALL_SYNTHETIC_PUBLICATION_ASSERTIONS_PASSED');
```

### 5.4 Cách đọc kết quả và giới hạn của oracle

Khi chạy nguyên block, dòng cuối kỳ vọng là `ALL_SYNTHETIC_PUBLICATION_ASSERTIONS_PASSED`. Điều đó chứng minh các phép so và assertions của **fixture này** nhất quán; không chứng minh đã cấu hình SAP. Thông tin ngắn để tự kiểm:

| Ca độc lập | Dữ kiện candidate | Kết luận của lab |
|---|---|---|
| A | U_A/P1, F01–F05 | PASS_FIXTURE, 5 khóa |
| B | U_B/P1, F06–F08 | PASS_FIXTURE, 3 khóa |
| C | U_AB/P1, F01–F08 | PASS_FIXTURE, 8 khóa |
| D | U_NONE, request hoàn tất rỗng | PASS_FIXTURE cho tập rỗng theo hợp đồng |
| F | U_A có thêm F11/F12 | HOLD_DATA, extra 2 dù tiền không đổi |
| G | U_A thiếu F03 | HOLD_DATA, missing 1 dù tiền không đổi |
| H | U_A có hai amount sai bù nhau | HOLD_DATA, changed 2 |
| I | Giao thêm một bản F03 | HOLD_STRUCTURE, khóa trùng |
| J | Thay F01 bằng dòng cùng company từ S4B | HOLD_DATA, namespace không khớp |
| K | P2 nhưng còn output P1 của U_AB | Extra 3 khi đủ ngữ cảnh; UNKNOWN nếu ảnh quyền chưa xác minh |
| L | U_AB/P2, chỉ F01–F05 | PASS_FIXTURE, 5 khóa |
| Denial | U_BLOCK, trạng thái SYN_DENIED và không có dòng | PASS_EXPECTED_DENIAL_FIXTURE |

Các ca không cộng dồn. `G` được tạo từ base đúng, không tạo từ `F` rồi bỏ tiếp một dòng. Nếu cộng dồn, số chênh lệch không còn là bằng chứng cho một lỗi riêng.

Một số giới hạn cần giữ nguyên:

- `context` là dữ kiện được truyền vào mô phỏng. Nó không tự phát hiện user ID, runtime version hay ảnh quyền thực tế.
- `simulate` không cài lại cơ chế enforcement của SAP. Nó chỉ biểu đạt allowlist đơn giản cùng một grain.
- Không mô hình hóa nhiều DAC với các dạng operator/hierarchy, quyền object phức tạp, cache hay propagation giữa các space.
- `groups` tính trên các dòng synthetic đã có đầy đủ. Nó không biết consumer có phân trang, suppress zero hay refresh dữ liệu cũ nếu hồ sơ không nêu.
- Cổng cấu trúc từ chối khóa/payload không hợp lệ của lab. Nó không thay validation theo schema và release thật.
- Payload kiểm chỉ gồm bốn trường đã liệt kê; nếu consumer cần thêm account, product hoặc role tiền thì phải đưa chúng vào hợp đồng và expected, không tự nhận đã kiểm mọi cột.

## 6. Runbook triển khai được đề xuất, không thực hiện trong bài

### 6.1 Trước thay đổi: khóa phạm vi và người chịu trách nhiệm

Người phụ trách sản phẩm dữ liệu chuẩn bị phiếu `PUB03` với object technical ID, owner và audience. Chủ dữ liệu xác nhận bộ scope được phép, chủ định danh xác nhận dạng identifier của đúng route, người mô hình hóa xác nhận mapping và lineage. Người quyết định công bố phải biết các consumer hoặc object phụ thuộc bị ảnh hưởng.

Không cần thu thập toàn bộ lịch sử quyền hay mọi bản ghi nguồn của tổ chức. Chỉ đọc các chi tiết cần cho sản phẩm và persona được phép kiểm. Nếu hồ sơ cấp quyền chứa dữ liệu cá nhân, dùng mã tham chiếu tới hồ sơ trong hệ thống được kiểm soát; không sao chép toàn bộ danh sách vào biên bản phát hành rộng.

Preflight của kế hoạch cần xác nhận:

- Loại space và loại đối tượng hỗ trợ phương án DAC đã chọn.
- Permission source đúng schema, đúng phiên bản projection và có người chịu trách nhiệm cập nhật/thu hồi.
- Output ở điểm áp dụng còn đủ criteria và giữ mã đúng dạng chuỗi.
- View/model runtime có thể liên kết với bản định nghĩa được duyệt.
- Các lớp persistence/ảnh dữ liệu hoặc consumer phụ thuộc đã được xét tác động.
- Persona kiểm được chủ hệ thống cho phép; không mượn tài khoản rộng hơn để làm “chuẩn”.

Thiếu một bằng chứng bắt buộc thì ghi rõ chủ bổ sung. Không biến cổng UNKNOWN thành PASS bằng cách bỏ tiêu chí hoặc tự cấp quyền thử.

### 6.2 Thiết kế thay đổi tại object đã chốt

Trên bản thiết kế được giao cho người có quyền, đối chiếu bảng M3 với từng cột output. Trong kế hoạch SAP view, phần `Data Access Controls` ở output node là nơi kiểm danh sách control và mapping; các mục đi qua source/dimension cần được truy lại đúng phụ thuộc. Không đánh dấu đã gắn control chỉ từ một đường nối trong hình minh họa.

Nếu phương án là gắn trực tiếp vào analytic model hoặc dùng DAC qua dimension, phải lập bảng tương ứng theo tài liệu và khả năng của model đó. Không sao chép nguyên bảng M3 sang một cột dimension có nghĩa khác. Với model có biến, cần kiểm các hạn chế mapping được tài liệu hiện hành nêu; bài không giả định mọi tổ hợp dimension/variable đều khả dụng.

Một đề xuất bổ sung DAC vào object đang có control khác cũng cần đánh giá riêng. Không tự suy tập hợp kết quả là OR hay AND từ số biểu tượng trong panel. Bài chỉ dùng một control đơn giản và một mapping được chốt, nên oracle không chứng minh tổ hợp nhiều control.

### 6.3 Triển khai và quan sát do người có quyền thực hiện

Trong một dự án thật, bước triển khai chỉ diễn ra sau phê duyệt và theo quy trình của tenant. Người thực hiện lưu liên kết thay đổi, định nghĩa/phiên bản, trạng thái phụ thuộc và thời điểm. Sau đó đối chiếu đường consumer đã được duyệt, không chuyển sang object khác chỉ vì dễ ra số hơn.

Đối với SAC live, SAP yêu cầu quyền tiêu thụ tương ứng và việc lọc DAC gắn với user ID. Một test connection thành công không chứng minh các dòng trả về đúng quyền. Không đưa thông tin đăng nhập hay user thật vào bài để “hoàn tất” bước này. [SAP: Consume Data in SAP Analytics Cloud via a Live Connection](https://help.sap.com/docs/SAP_DATASPHERE/d4f3c5a0bb074d09ae9b42b2b9bd7a08/a2c5486c03174620be9de3c8c769ce54.html)

Bằng chứng cần ghi cho mỗi persona:

| Mục | Ví dụ cách ghi trong hồ sơ thật |
|---|---|
| Định danh kiểm | Mã persona được duyệt và tham chiếu bảo mật tới danh tính, không ghi secret |
| Object/route | Technical ID, model version, fact source, consumer path |
| Context dữ liệu | Snapshot/cut, kỳ, ledger, biến/filter hiệu lực, currency role |
| Context quyền | Ảnh permission projection, mapping và phạm vi đã được xác nhận |
| Trạng thái query | Hoàn tất, partial, error hay expected denial; không dùng bảng rỗng thay mọi trạng thái |
| Coverage | Toàn scope hay mẫu; cách chứng minh bao phủ không có khoảng bỏ sót |
| Đối chiếu | Khóa/nhóm thiếu/thừa/lặp, payload và từng tổng currency |
| Kết luận | PASS/HOLD/UNKNOWN cho đúng cổng, owner và điều kiện kiểm lại |

Đây là schema bằng chứng, không phải yêu cầu tạo log giả. Nếu chưa đọc được runtime/version, ghi `UNKNOWN` ở đúng ô và giữ cổng phát hành.

### 6.4 Preview là bằng chứng có giới hạn

SAP có `View as User` để xem tác động DAC, nhưng công cụ chỉ mô phỏng các control đã deploy trong current space và có giới hạn khi nguồn/đối tượng được chia sẻ qua space. Data Viewer cũng có giới hạn hiển thị. Vì vậy một preview thuận lợi không thay phép kiểm consumer cuối với ngữ cảnh được phép; không tự coi thao tác mô phỏng persona là đã đăng nhập như persona đó. [SAP: Viewing Object Data](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/viewing-object-data-b338e4a.md)

Bài không hướng dẫn dùng tính năng đó trên người dùng thật. Khi một kế hoạch được phê duyệt cho sandbox, chỉ người có quyền mới thực hiện, lưu đúng giới hạn và đối chiếu expected riêng. Ảnh chụp năm dòng đầu không chứng minh không có dòng thừa ở phần chưa hiển thị; tổng toàn chart không chứng minh F03 vẫn hiện diện.

## 7. Sản phẩm mẫu: từ phê duyệt P1 đến kết luận sau P2

### 7.1 Chuỗi đầu-cuối

Nhóm báo cáo nhận yêu cầu công bố số liệu tháng 11 theo `PUB03`. Đầu vào là 14 raw và projection P1; output nghiệp vụ chọn 12 dòng. Người kiểm dựng expected của từng persona trước, chốt M3, ghi đường `V_FACT_SEC@3 → AM_NET@2 → SAC_LIVE_LAB`. Mã oracle xác nhận ca A–D và các persona namespace khác.

Đến thời điểm kiểm lại giả định, chủ quyền đã phê duyệt P2 bỏ phạm vi VN20 của U_AB. Nhóm không đổi dữ liệu C17 để làm tổng khớp; chỉ dùng expected P2 riêng. Candidate còn tám dòng bị giữ HOLD vì F06/F07/F08 không còn thuộc expected hiện tại. Candidate năm dòng đúng được ghi PASS **trong fixture**; runtime và việc công bố thật vẫn chưa được thực hiện.

Sản phẩm bàn giao gồm:

1. Hợp đồng đối tượng/route và bảng M3.
2. Bảng expected từng persona theo P1/P2.
3. Ma trận ca đối chứng cho khóa, payload, currency và trạng thái request.
4. Biên bản P1, biên bản P2 và liên kết quyết định thu hồi giả định.
5. Danh sách bằng chứng runtime/consumer còn thiếu, với owner dự kiến.

### 7.2 Vì sao chọn các quyết định thiết kế này?

| Quyết định | Lý do | Sai lệch được bộ kiểm bắt |
|---|---|---|
| Giữ đủ SYS/CLIENT/COMPANY tại điểm bảo vệ | Cùng VN10 có nhiều namespace, không được gộp quyền theo nhãn | F09/F10 không thuộc U_A |
| Giữ khóa chi tiết trước lớp report | Tổng không thấy dòng 0 hoặc cặp bù trừ | G mất F03, F thừa F11/F12 |
| Expected độc lập theo persona và ảnh quyền | Không dùng một user rộng làm chuẩn cho mọi user | K giữ HOLD sau thu hồi P2 |
| Tách trạng thái request khỏi số dòng | Expected denial, tập rỗng và error có nghĩa khác nhau | U_NONE khác U_BLOCK và ERROR |
| Giữ cổng metadata/runtime ngoài oracle | Các hằng context không phải quan sát tenant | Mô phỏng PASS không thành phát hành SAP |

Nếu scope nguồn hoặc ảnh quyền chưa được xác nhận, chuỗi dừng trước kết luận dữ liệu hiện tại. Nếu amount sai nhưng phạm vi đúng, giao chủ mô hình/dữ liệu điều tra, không đổi quyền để “chữa” số. Nếu một quyền bị thu hồi mà chưa có bằng chứng consumer đọc lại đúng P2, giữ HOLD phát hành và bảo toàn lịch sử quan sát; không nói đã thu hồi thành công trong mọi bản sao/tệp đã có.

### 7.3 Hai biên bản không được ghi đè nhau

```text
Artifact: PUB03-P1 / SYNTHETIC / IN_MEMORY
Data: C17; ledger 0L; posting [2026-11-01, 2026-12-01)
Design contract: V_FACT_SEC@3; DAC_SCOPE@3; M3; AM_NET@2
Route contract: SAC_LIVE_LAB
Persona: U_AB; permission image P1
Expected / actual fixture: F01-F08 / F01-F08
Rows / distinct business keys: 8 / 8
Missing / extra / changed payload: 0 / 0 / 0
Groups: 4; SourceRows sum: 8
Control minor: VND 1600000; USD 14000
Decision: PASS_FIXTURE for P1 only
SAP deployment / runtime / consumer readback: NOT_EXECUTED
Publication approval: NOT_GIVEN_BY_THIS_ARTIFACT

Artifact: PUB03-P2-STALE / SYNTHETIC / IN_MEMORY
Data: same C17; policy requirement P2
Persona: U_AB; expected F01-F05
Candidate: F01-F08, labelled as a current P2 observation
Missing / extra / changed payload: 0 / 3 / 0
Extra fixture keys: F06, F07, F08
Observed candidate minor: VND 1600000; USD 14000
Expected current minor: VND 1000000; USD 12000
Decision: HOLD_DATA for current P2 fixture
P1 record retained: YES
Next: establish permitted policy/runtime evidence and re-evaluate exact route
SAP deployment / runtime / consumer readback: NOT_EXECUTED
```

Nếu candidate cũng ghi `observedPolicy=P1` trong khi hợp đồng yêu cầu P2, oracle trả UNKNOWN_CONTEXT trước khi chứng nhận dữ liệu P2. Báo cáo chênh lệch tám so với năm dòng có ích cho điều tra, nhưng không được giả vờ đã chứng minh ảnh quyền thật đang dùng.

### 7.4 Tiêu chí nghiệm thu khép kín sản phẩm mẫu

Các tiêu chí dùng chính đầu vào và oracle đã nêu, không tạo một ca khác. Chúng nối hồ sơ thiết kế, kiểm chứng và quyết định bàn giao thành một sản phẩm có thể tự kiểm lại; bằng chứng tenant thật vẫn ở cổng riêng.

| Given — Dữ kiện | When — Phép kiểm trong fixture | Then — Kết luận đúng phạm vi |
|---|---|---|
| PUB03/C17, P1/U_A và M3 đủ ba criteria | Chọn theo allowlist rồi so expected F01–F05 | 5 khóa; missing/extra/changed đều 0; 2 nhóm, VND1000000/USD12000 minor; PASS_FIXTURE, chưa PASS runtime |
| Cùng U_A/P1 nhưng thêm F11/F12 | So khóa, nhóm và SourceRows trước total | Extra 2; nhóm TH10/VND có 2 đóng góp; HOLD_DATA dù tổng vẫn bằng U_A |
| Hai ca độc lập: bỏ F03, hoặc sửa F01/F02 như H | So hiện diện khóa và payload dòng với expected | Missing 1 ở ca mất dòng 0; changed 2 ở H; cả hai HOLD, không chấp nhận từ report total |
| C17 không đổi, yêu cầu P2/U_AB | Xác minh ảnh quyền rồi so candidate với F01–F05 | Quan sát P1 tạo UNKNOWN_CONTEXT; đủ context P2 nhưng còn F01–F08 tạo extra 3/HOLD_DATA; giữ lịch sử P1 |
| U_NONE và U_BLOCK có ngữ cảnh khác nhau | Kiểm state, coverage và tập trả về theo từng hợp đồng | COMPLETE rỗng phù hợp U_NONE; SYN_DENIED không có dòng phù hợp U_BLOCK; ERROR/partial không thay hai kết quả đó |
| M3 chỉ có ảnh design và oracle đã đạt | Lập hai biên bản, owner và bằng chứng còn thiếu | PASS_FIXTURE theo đúng ảnh quyền; runtime UNKNOWN/NOT_EXECUTED và HOLD phát hành; không tự sửa quyền hoặc dựng log |

**Nhánh ngoại lệ:** Nếu chỉ được xem nhóm tổng, ghi rõ H chưa được chứng minh ở grain dòng vì cả amount nhóm và SourceRows vẫn khớp. Nếu thiếu quyền đọc bằng chứng cần thiết, chuyển tham chiếu tới người có trách nhiệm xác minh trong phạm vi được duyệt; không tự mở thêm quyền hoặc xuất dữ liệu để lấp khoảng thiếu.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả trong tình huống | Hướng xử lý |
|---|---|---|
| Chỉ bật Expose for Consumption | Xác định khả năng truy cập không đồng nghĩa đã hạn chế dòng | Chốt object/route, control và bằng chứng đúng scope trước phát hành |
| Chọn DAC đúng tên nhưng bỏ criteria | Cùng company có thể bị hiểu sai namespace | Đọc lại đủ ba mapping, kiểu và miền giá trị; chưa đủ giữ HOLD |
| Gắn control vào object không nằm trên đường consumer | Hồ sơ có biểu tượng nhưng không nối được với readback | Đối chiếu dependency/technical ID của đường đã được duyệt, không đổi route tùy ý |
| Tin dimension bị ẩn là fact đã được lọc | Số đo có thể vẫn còn ngoài hợp đồng | Kiểm đúng phương án áp dụng và tập fact/nhóm; không chỉ label |
| Dùng tổng ròng làm bằng chứng quyền | F11/F12 làm lộ thêm hai dòng mà tổng không đổi | So tập khóa và group key, giữ nhóm net 0 khi kiểm |
| Bỏ dòng 0 để biểu đồ sạch hơn | F03 biến mất, count đóng góp sai | Kiểm hiện diện khóa/SourceRows riêng với total |
| Lấy account quản trị làm expected của U_A | Khác audience nên không so tương đương | Expected riêng theo scope được phê duyệt cho U_A |
| Tập rỗng nào cũng ghi PASS | Query lỗi hoặc thiếu coverage bị che thành deny đúng | Giữ state/coverage/error và ngữ cảnh danh tính |
| Đổi nhãn P1 thành P2 | Không thực hiện được thu hồi trong dữ liệu quan sát | Giữ hai biên bản và expected riêng, xác minh ảnh quyền hiệu lực |
| Chuyển hoặc bỏ control để giữ persistence | Có thể làm thay đổi ranh giới bảo vệ ngoài ý định | Đánh giá dependency và kế hoạch refresh cùng owner; không tự bỏ bảo vệ |
| Xem preview như kiểm hoàn tất mọi consumer | Giới hạn current space, mẫu và runtime không được xét | Ghi giới hạn, kiểm route cuối trong phạm vi được cấp phép |
| Mã oracle đạt nên tuyên bố đã bảo vệ SAP | Lẫn mô hình tổng hợp với enforcement thật | Ghi PASS_FIXTURE; runtime/configuration/consumer chưa thực hiện |

## Bài thực hành

Chỉ thao tác trên bảng trong bài hoặc các mảng của oracle. Không tạo permission thật, không đăng nhập persona thật và không gọi endpoint. Các bài độc lập; khôi phục base đúng trước mỗi biến thể.

### Bài 1. Hoàn thiện hồ sơ áp dụng

**Đầu vào:** PUB03, projection P1 và output có đủ SYS/CLIENT/COMPANY. Một bản mapping đề xuất chỉ có COMPANY→COMPANY vì tên công ty không trùng trong biểu đồ người kiểm đang xem.

**Đầu ra cần nộp:** Bảng mapping đủ criteria của hợp đồng; hai khóa chứng minh COMPANY riêng không đủ; một kết luận cho đề xuất hiện tại và ba nhóm bằng chứng phải có trước khi đánh giá runtime. Không yêu cầu đổi quyền hoặc thử đọc thêm dữ liệu thật.

### Bài 2. Tổng đúng nhưng phạm vi sai

**Đầu vào:** U_A/P1, candidate gồm F01–F05 cộng F11/F12, trạng thái hoàn tất và coverage đầy đủ trong fixture.

**Đầu ra cần nộp:** Số dòng/khóa, missing/extra/changed, hai tổng minor, số nhóm và SourceRows của nhóm thừa. Nêu chính xác cổng nào giữ HOLD và vì sao tổng không bắt được lỗi.

### Bài 3. Hai lỗi không làm đổi total

**Đầu vào:** Hai candidate độc lập từ base U_A. Z bỏ F03. H giữ mọi dòng nhưng F01=1100000 và F02=-100000. Ngữ cảnh còn lại đúng P1/C17.

**Đầu ra cần nộp:** Với từng candidate, tính count, thiếu/thừa khóa và số payload sai. Nêu phép kiểm cần giữ ở consumer tổng hợp khi không hiển thị từng chứng từ; không coi count bằng nhau là đủ.

### Bài 4. Bàn giao sau thu hồi

**Đầu vào:** P2 được giả định đã duyệt, nhưng candidate hiện tại của U_AB còn F01–F08. Tình huống A ghi ảnh quyền quan sát P1; tình huống B ghi đủ context P2 và đó là bộ dòng candidate cần kiểm. Tình huống C có output F01–F05 với context P2 đúng trong fixture.

**Đầu ra cần nộp:** Kết luận khác nhau cho A/B/C; count/total expected hiện tại; phạm vi cần giữ lại ở biên bản P1. Liệt kê bằng chứng thật còn thiếu mà oracle không thể tạo.

### Bài 5. Bảng rỗng và request bị từ chối

**Đầu vào:** U_NONE có quyền mở object nhưng không có grant; U_BLOCK không có quyền mở object theo hợp đồng. Ba phản hồi: COMPLETE/COMPLETE/[]; SYN_DENIED/[]; ERROR/[]. Các nhãn chỉ dùng trong lab.

**Đầu ra cần nộp:** Ghép phản hồi đúng dự kiến cho từng persona; xác định trường hợp không được PASS; giải thích vì sao không thêm grant chỉ để kết quả hết rỗng. Với U_UNKNOWN, nêu kết luận trước khi biết metadata.

### Bài 6. Viết phiếu bàn giao không vượt bằng chứng

**Đầu vào:** Oracle P1 của U_AB đạt 8 khóa/4 nhóm; người viết chưa quan sát tenant hoặc consumer thật. Modeler có ảnh bản thiết kế M3, nhưng chưa nối được ảnh đó với runtime hiện hành.

**Đầu ra cần nộp:** Một đoạn biên bản tối đa tám dòng nêu scope, expected, kết quả cục bộ, UNKNOWN/HOLD và owner/bằng chứng tiếp theo. Phân biệt chọn trường hiển thị, quyền mở object, quyền dòng và phê duyệt phát hành.

<details>
<summary>Đáp án gợi ý cho sáu bài thực hành</summary>

**Bài 1.** Cần SYS→SYS, CLIENT→CLIENT, COMPANY→COMPANY theo M3. F01 và F09 cùng company/document/item nhưng khác client; F01 và F10 khác system. Khóa bảy trường của ba dòng khác nhau. Đề xuất chỉ map company chưa đáp ứng hợp đồng, giữ HOLD thiết kế. Ba nhóm bằng chứng: chính sách/identity/projection đã duyệt; object–mapping–lineage–runtime đúng phiên bản; readback consumer hoàn tất, cùng data/policy cut và audience.

**Bài 2.** Candidate 7 dòng/7 khóa, missing 0 / extra 2 / changed 0; VND 1000000/USD 12000 minor vẫn bằng U_A. Có ba nhóm thay vì hai; nhóm S4A/100/TH10/VND có NetMinor 0 và SourceRows 2. Giữ HOLD_DATA vì tập dòng thừa, không dùng việc net bằng 0 để bỏ qua công ty ngoài expected.

**Bài 3.** Z còn 4 dòng/4 khóa, missing 1 / extra 0 / changed 0; H vẫn 5 dòng/5 khóa, missing 0 / extra 0 / changed 2. Cả hai giữ VND 1000000/USD 12000 minor. Z làm SourceRows nhóm VND từ 3 còn 2; H cần so payload/nhóm chi tiết phù hợp, vì count và total cùng đúng. Một ảnh tổng hợp chỉ có total không đủ chứng nhận hai trường hợp. Riêng H, cả các nhóm SYS/CLIENT/COMPANY/CURRENCY và SourceRows đã nêu cũng không đổi vì F01/F02 thuộc cùng nhóm; phải đối chiếu payload ở grain dòng, không tuyên bố báo cáo tổng hợp đã chứng minh mọi amount chi tiết.

**Bài 4.** Expected P2: F01–F05, 5 khóa, 2 nhóm, VND 1000000/USD 12000 minor. A: UNKNOWN_CONTEXT vì ảnh quan sát chưa khớp yêu cầu. B: HOLD_DATA với extra 3 F06–F08; candidate VND 1600000/USD 14000. C: PASS_FIXTURE P2, không phải PASS SAP. Giữ biên bản P1 đã đúng cho phạm vi/lần quan sát P1. Còn thiếu identity/runtime thực, ảnh projection quyền và cut, consumer query/readback/coverage, bằng chứng phê duyệt và người quyết định phát hành.

**Bài 5.** U_NONE + COMPLETE/COMPLETE/[] là tập rỗng phù hợp. U_BLOCK + SYN_DENIED/[] là expected denial của lab. ERROR không chứng minh deny đúng hoặc tập rỗng hoàn tất; COMPLETE rỗng cũng không thay expected denial U_BLOCK. Không tự thêm grant vì sẽ đổi chính sách đã duyệt. U_UNKNOWN giữ UNKNOWN_CONTEXT, không tự kết luận không có quyền hay cấp mới.

**Bài 6.** Ví dụ: “PUB03/C17; ledger 0L/tháng 11; persona U_AB/P1. Expected 8 khóa/4 nhóm; VND 1600000/USD 14000 minor. Oracle trong bộ nhớ khớp, PASS_FIXTURE. SAP deployment và consumer readback NOT_EXECUTED. M3 mới có bằng chứng design, runtime UNKNOWN. Giữ HOLD phát hành; owner kỹ thuật liên kết phiên bản và người kiểm được phép đọc lại đúng route. Chủ quyền xác nhận projection/identity; chủ báo cáo quyết định khi đủ cổng.” Field selection không phải quyền dòng; quyền mở object không phải grant phạm vi; không cổng nào ở đây tự cấp phê duyệt phát hành.

</details>

## Câu hỏi tự kiểm tra

Tự trả lời nhanh theo PUB03, không chạy hay thay đổi tenant.

1. Vì sao view bật Expose for Consumption và analytic model dùng view đó không được xem là cùng một bằng chứng đã kiểm quyền?
2. Nếu phiên bản định nghĩa view/DAC/model không đổi nhưng projection chuyển P1 sang P2, expected hiện tại có thể đổi không? Vì sao?
3. Chỉ có hai nhóm U_A đúng amount và SourceRows, có thể kết luận mọi amount F01–F05 đúng không? Chỉ ra phản ví dụ đã có.
4. Vì sao identifier của permission entity và criteria SYS/CLIENT/COMPANY không dùng thay nhau chỉ vì đều là chuỗi?
5. Quyền báo cáo hiện tại đúng có chứng minh một CSV xuất trước khi thu hồi cũng không còn được đọc không? Cần tách những phạm vi nào?
6. Preview View as User có vẻ đúng, vì sao vẫn cần bằng chứng đúng consumer route và runtime thay vì nhận đã đăng nhập như persona?
7. Nếu U_NONE nhận ERROR kèm bảng rỗng, kết luận gì và có nên thêm grant tạm để kiểm cho ra số không?

<details>
<summary>Đáp án gợi ý cho bảy câu hỏi tự kiểm tra</summary>

**Câu 1.** Object và đường tiêu thụ khác nhau cần hợp đồng/readback tương ứng. Expose mô tả khả năng tiêu thụ, không tự tạo policy dòng hoặc xác nhận consumer đang dùng đúng view/runtime. Kết quả view riêng không thay AM_NET qua SAC_LIVE_LAB.

**Câu 2.** Có. P2 bỏ G04 của U_AB, expected từ F01–F08 còn F01–F05 dù C17 và định nghĩa không đổi. Ảnh dữ liệu quyền là đầu vào riêng, nên tên/phiên bản DAC không đủ xác định scope hiện được cấp.

**Câu 3.** Không. H giảm F01 từ 1200000 xuống 1100000 và tăng F02 từ -200000 lên -100000; cùng nhóm VND nên net1000000/SourceRows3 vẫn đúng. So payload ở grain dòng mới bắt changed2; report nhóm phải giữ giới hạn đó.

**Câu 4.** Identifier trả lời ai đang đọc, criteria mô tả scope mà identity đã được duyệt. Cùng kiểu chuỗi không chứng minh cùng miền nghĩa; map user sang company có thể lọc sai. Phải xác minh identity theo route và map từng criteria đúng cột output M3.

**Câu 5.** Không. Quyền đọc hiện tại, quyền xuất và vòng đời/retention của hiện vật đã rời hệ thống là các phạm vi khác nhau. Hồ sơ nêu audience, vị trí và người quản lý hiện vật được phép; không khẳng định thu hồi mọi bản sao chỉ từ query hiện tại hoặc tự tìm dữ liệu ngoài phạm vi.

**Câu 6.** Preview là công cụ quan sát có điều kiện DAC đã deploy/current space và có giới hạn, không tự chứng minh identity hay query consumer cuối. Cần đúng object/route, runtime, cut, policy và coverage của lần đọc được phép; chưa có thì UNKNOWN/HOLD, không nhận đã thử thực tế.

**Câu 7.** HOLD_RESPONSE: ERROR không chứng minh tập rỗng hoàn tất hoặc deny đúng. Giao owner xử lý lỗi/thiếu bằng chứng trong phạm vi duyệt; không thêm grant vì sẽ đổi chính sách thay vì kiểm chính sách ban đầu. U_NONE đúng trong fixture cần COMPLETE/coverage COMPLETE và không có dòng.

</details>

## Checklist nghiệm thu

- [ ] PUB03 ghi standard space/HANA, object technical ID, AM_NET và SAC_LIVE_LAB; không đánh tráo bằng view/CSV khác.
- [ ] Quyền mở object, scope dòng, field selection và phê duyệt phát hành là các cổng riêng.
- [ ] Projection P1/P2 liên kết quyết định duyệt và identity; nhãn chính sách không thay bằng chứng nội dung.
- [ ] Điểm áp dụng còn đủ SYS/CLIENT/COMPANY theo M3, giữ namespace/dạng chuỗi; control trực tiếp/source/dimension được truy đúng lineage.
- [ ] Design-time tách khỏi runtime và phụ thuộc persistence; thiếu ảnh quyền hiệu lực ghi UNKNOWN, không tự bỏ DAC.
- [ ] C17 chọn đúng 12 trong 14 raw; bảy trường khóa, dấu tiền, currency và CENTER được giữ theo hợp đồng.
- [ ] Expected độc lập từng persona/P1/P2; giữ F03=0 và cặp TH10 bù tổng trong ca âm, không dùng admin làm chuẩn.
- [ ] So thiếu/thừa/lặp và payload dòng; H không được nhận PASS chi tiết chỉ từ group totals/SourceRows.
- [ ] Report giữ group key SYS/CLIENT/COMPANY/CURRENCY và SourceRows; không trộn VND/USD hay nhóm rỗng với dòng amount0.
- [ ] U_NONE rỗng hoàn tất, U_BLOCK expected denial và U_UNKNOWN/ERROR/partial có kết luận khác nhau; lỗi không tạo quyền tạm.
- [ ] Biên bản P1/P2 giữ riêng, owner/coverage/điều kiện kiểm lại rõ; preview không thay runtime consumer cuối.
- [ ] Chỉ nhận PASS fixture trong bộ nhớ; không chứa dữ liệu thật/secret, không tự đổi quyền, export, kết nối, deploy hoặc công bố SAP.

## 8. Điều cần giữ khi chuyển sang một môi trường thật

Bài học hoàn thành khi người học chỉ ra được **quy tắc nào gắn vào object nào, qua mapping nào, dưới danh tính nào, trên ảnh dữ liệu/quyền nào và được kiểm bằng tập expected nào**. Phải giải thích được cả trường hợp không có dòng hợp lệ, request bị từ chối và ngữ cảnh chưa đủ, chứ không chỉ ca analyst nhìn thấy số tiền mong muốn.

Trong hồ sơ PUB03, mapping đúng và oracle đúng chỉ là bằng chứng thiết kế/cục bộ. Để nghiệm thu thật còn cần quy trình được duyệt, đúng quyền thao tác, runtime phụ thuộc và readback consumer cùng ngữ cảnh. Không có số liệu hay đoạn mã nào trong bài cho phép tự tạo, mở rộng hoặc vô hiệu hóa quyền trên SAP.

Nếu thay đổi policy, schema criteria, source lineage, dimension association, persistence hoặc đường consumer, xem lại phạm vi chứng nhận và các persona bị ảnh hưởng. Chỉ sửa phần đã được giao; giữ lịch sử các lần kiểm thay vì đổi chuẩn để làm một output hiện tại trông đúng. Một tổng khớp là tín hiệu tốt, nhưng **đúng tập dòng được phép** mới là trọng tâm của bài này.

## Tài liệu tham khảo

Các nguồn SAP chính thức được mở/đối chiếu ngày **17/12/2026**. Khi áp dụng thật, kiểm lại release, loại space, object và đường tiêu thụ. PUB03, schema, persona, fixture, nhãn quyết định và oracle là thiết kế học tập; không phải API hay bộ kiểm chuẩn do SAP cung cấp.

1. [Securing Data with Data Access Controls](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Access-Control/securing-data-with-data-access-controls-a032e51.md): ranh giới DAC, permission entity, loại space và chiến lược bảo vệ.
2. [Create a Single Values Data Access Control](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Access-Control/create-a-single-values-data-access-control-5246328.md): identifier và criteria của nguồn quyền.
3. [Apply a Data Access Control to a Graphical or SQL View](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/8f79fc80d6134a89a03837a205d340cd.html): điểm áp dụng, mapping và control đi qua nguồn/dimension.
4. [Create an Association to Define a Semantic Relationship Between Entities](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/create-an-association-to-define-a-semantic-relationship-between-entities-66c6998.md): mapping dimension và tùy chọn áp control dimension vào fact.
5. [Saving and Deploying Objects](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/saving-and-deploying-objects-7c0b560.md): khác biệt design/runtime và phụ thuộc triển khai.
6. [Persisted Views and Data Access Control](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/persisted-views-and-data-access-control-7a4a983.md): tác động vị trí/thay đổi DAC lên persistence.
7. [Viewing Object Data](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/viewing-object-data-b338e4a.md): preview, giới hạn hiển thị và View as User.
8. [Exposing Data For Consumption](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/40ec77ec24f244279a81448969a7e769.html): object và đường công bố được hỗ trợ.
9. [Consume Data in SAP Analytics Cloud via a Live Connection](https://help.sap.com/docs/SAP_DATASPHERE/d4f3c5a0bb074d09ae9b42b2b9bd7a08/a2c5486c03174620be9de3c8c769ce54.html): quyền tiêu thụ và danh tính trên đường SAC live.
