# Tạo replication flow cho bộ dữ liệu giao dịch mẫu

> **Trọng tâm bài học:** Thiết kế một replication flow có hợp đồng nguồn, khóa, ánh xạ và bộ bằng chứng đối soát đủ để người khác kiểm lại. **Nguyên tắc cốt lõi:** Chỉ chấp nhận bản chép khi đúng tập khóa và nội dung tại cùng mốc tham chiếu; số dòng, tổng tiền hoặc trạng thái Active không thể tự chứng minh delta đã tới đích.

Một replication flow đáng tin không chỉ có nguồn, đích và nút Run. Người thiết kế phải nói rõ **đang chép tập bản ghi nào, nhận diện một dòng bằng gì và dùng bằng chứng nào để chấp nhận kết quả**. Bài này đi từ hợp đồng dữ liệu đến bản thiết kế flow và bộ kiểm chứng cho dữ liệu giao dịch tổng hợp.

Toàn bộ tên space, bảng, người dùng, chứng từ, số tiền và mốc thời gian bên dưới là dữ kiện học tập do bài tạo ra. Không có tenant SAP được kết nối; không tạo bảng, bật Delta Capture, cấp quyền, deploy hay chạy flow thật. Các bước giao diện là walkthrough thiết kế. Mã JavaScript chỉ xử lý hằng dữ liệu trong bộ nhớ, không gọi SAP, không ghi tệp và không phải mã CDC của sản phẩm.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Chốt source object, target object, grain, khóa và phạm vi nạp trước khi mô tả thao tác giao diện.
- Lập cấu hình cho một flow có initial load và delta, phân biệt thiết kế, deploy, run và nghiệm thu dữ liệu.
- Kiểm tra ánh xạ cột, kiểu dữ liệu, khóa và lựa chọn xử lý đích mà không xóa dữ liệu để che lỗi.
- Đọc một bộ bằng chứng dự kiến gồm run, object, thời điểm và kết quả đối soát, thay vì chỉ nhìn trạng thái xanh.
- Phát hiện bản chép cũ hoặc sai phạm vi ngay cả khi số dòng, tổng giá trị và tổng chi phí đều không thay đổi.

Bài tập trung vào **tạo một flow có thể kiểm chứng**. Không khảo sát lại toàn bộ ma trận connector; không xây mô hình phân tích, báo cáo SAC, kế hoạch hay luồng ghi ngược. Những lớp tiêu thụ đó chỉ được nhắc đến để không nhầm raw ingestion với dữ liệu đã được phân quyền và định nghĩa KPI.

## 1. Chọn một ca đủ nhỏ nhưng không dễ đánh lừa

### 1.1. Kiến trúc của tình huống

Đội dữ liệu chuẩn bị một bộ chứng từ tổng hợp để luyện nạp vào vùng raw của SAP Datasphere. Chọn **standard space, local table trên SAP HANA**, không chọn file space. Bảng nguồn được giả định đã do người quản trị lab chuẩn bị, deploy, khai báo khóa và bật Delta Capture hợp lệ. Đây là tiền điều kiện của tình huống, không phải kết quả bài đã quan sát.

```text
Standard space SP_TXN_LAB
  SRC_TXN_AB_V1             RF_TXN_AB_RAW_V1          RAW_TXN_AB_V1
  local source table   ---> replication flow   ---> local target table mới
  chỉ A100 và B200          một object               một bản trạng thái hiện tại
  có đủ grain/key           không tính KPI           giữ nguyên dữ liệu được duyệt

  SRC_TXN_ALL_V1  [nguồn rộng hơn, có C300, không được chọn]

  Raw target không được mặc nhiên cấp cho người đọc báo cáo.
  Phạm vi báo cáo và chính sách đọc được kiểm chứng ở lớp tiêu thụ riêng.
```

Sơ đồ quyết định dưới đây biểu diễn **hồ sơ thiết kế và phép kiểm synthetic**, không phải sơ đồ các thao tác SAP đã thực thi. Nhánh không đạt quay về bổ sung bằng chứng hoặc hợp đồng, không tự reset hay xóa target.

```mermaid
flowchart TD
  A["Hợp đồng AB: grain, khóa, 12 cột"] --> B{"Đúng object và đủ tiền điều kiện?"}
  B -->|Không| X["Dừng: xác minh phạm vi hoặc quyền"]
  B -->|Có trong thiết kế| C["Manifest source, target, mapping, load"]
  C --> D["Đặc tả baseline S1 và snapshot S2"]
  D --> E["Oracle: kiểm initial rồi update, delete, insert"]
  E --> F{"Khóa và payload khớp snapshot tham chiếu?"}
  F -->|Không| G["FAIL: lưu missing, extra, changed, duplicate"]
  G --> H["Rà object, cut-off và bằng chứng delta"]
  H --> C
  F -->|Có| I["PASS synthetic; SAP runtime chưa nghiệm thu"]
  X --> A
```

Đường đi này giúp tập trung vào cấu hình và bằng chứng, không giả vờ một alias là CDS chuẩn SAP. `SOURCE_ID`, client và ledger trong fixture là **cột dữ liệu tổng hợp** của bảng lab; chúng không biểu thị rằng một connection đang tự động kết nối nhiều hệ thống SAP. Khi thay bằng nguồn S/4HANA/CDS thật, phải xác minh lại object, cơ chế extraction/delta, quyền và điều kiện release tương ứng; không đổi tên connection rồi coi bài đã triển khai được.

SAP công bố hỗ trợ load type theo cả hai đầu và Delta Capture của local source. Vì vậy lựa chọn Initial and Delta ở đây phụ thuộc tiền điều kiện đã nêu, không suy từ việc nhìn thấy tên bảng trong danh sách. Tham khảo [ma trận source và target chính thức](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Acquiring-and-Preparing-Data-in-the-Data-Builder/select-source-and-target-connections-for-replication-flows-1089119.md).

### 1.2. Hợp đồng trước khi mở trình thiết kế

| Thuộc tính | Quyết định của ca học tập | Vì sao cần ghi lại |
|---|---|---|
| Space | `SP_TXN_LAB`, standard space | Không lẫn với file space hoặc space production |
| Source type | SAP Datasphere, local table | Không dùng alias lab như tên CDS được SAP phát hành |
| Source container | Space đang làm việc | Phải đúng space đã được giao |
| Source object duy nhất | `SRC_TXN_AB_V1` | Không chọn nguồn rộng `SRC_TXN_ALL_V1` |
| Ingestion scope | Mọi dòng của object AB đã duyệt | Không lọc bỏ DRAFT, kỳ cũ, client hoặc ledger khác ở bước chép raw |
| Target | Local repository, bảng mới `RAW_TXN_AB_V1` | Không ghi vào bảng báo cáo hoặc bảng có người dùng khác sở hữu |
| Flow technical name | `RF_TXN_AB_RAW_V1` | Dùng để gắn bằng chứng, không chỉ dựa vào nhãn dễ đổi |
| Grain | Một dòng chứng từ theo khóa bảy thành phần | Một số chứng từ không định danh duy nhất toàn bộ tập |
| Mapping | Một-một, giữ nguyên 12 cột dữ liệu | Không tạo KPI hoặc đổi dấu âm trong flow này |
| Load type | Initial and Delta | Cần baseline rồi tiếp nhận thay đổi |
| Delta Load Run | On Delta Interval, dự kiến 10 phút | Lựa chọn bài tập, không phải mặc định hay SLA SAP |
| Target population | Mới, riêng cho ca, dự kiến rỗng | Nếu phát hiện có dữ liệu thì dừng để xác minh quyền sở hữu |
| Production action | Không được thực hiện trong bài | Chỉ bàn thiết kế và dùng oracle synthetic |

Không thêm source row filter trong ca chính: bản thân object AB là hợp đồng phạm vi. Điều này không có nghĩa replication flow không có projection/filter; nó chỉ loại một biến số khỏi ca đầu tiên. Nếu thiết kế thật muốn thêm filter, phải đặc tả và thử riêng cả trường hợp dòng **đi vào hoặc rời khỏi** điều kiện sau update, không suy luận từ initial preview.

## 2. Dữ liệu gốc: grain, khóa và ý nghĩa số tiền

### 2.1. Từ điển tối thiểu

Bảng nguồn có 12 cột dữ liệu. Nhãn `r01` đến `r18` chỉ dùng trong tài liệu để chỉ dòng, **không phải cột nguồn, không phải khóa SAP và không được nạp vào target**.

| Cột | Kiểu logic dùng trong bài | Quy tắc |
|---|---|---|
| `SOURCE_ID` | Chuỗi, ví dụ `ERP1` | Mã nguồn gốc trong fixture, không phải tên connection |
| `CLIENT` | Chuỗi ba ký tự | Giữ `100`, không chuyển sang số để suy client hiện hành |
| `LEDGER` | Chuỗi hai ký tự | Phân biệt `0L` và `2L` |
| `COMPANY` | Chuỗi bốn ký tự | Phạm vi nạp đã duyệt chỉ A100/B200 |
| `FISC_YEAR` | Chuỗi bốn ký tự | Năm tài chính là thành phần khóa |
| `DOCUMENT` | Chuỗi sáu ký tự | Giữ các số 0 đầu |
| `ITEM` | Chuỗi ba ký tự | Hai item trong cùng chứng từ là hai dòng hợp lệ |
| `PERIOD` | Chuỗi hai ký tự | Không bỏ qua kỳ khi làm báo cáo |
| `STATE` | Chuỗi | Chỉ dùng `POSTED` hoặc `DRAFT` trong fixture |
| `CURRENCY` | Chuỗi ba ký tự | Không cộng USD với EUR |
| `AMOUNT` | Số thập phân có dấu, scale 2 | Giá trị giao dịch tổng hợp, không khẳng định là một chỉ tiêu tài chính SAP chuẩn |
| `COST` | Số thập phân có dấu, scale 2 | Chi phí tổng hợp, cùng currency của dòng |

Khóa logic và thứ tự khóa trong thiết kế:

```text
K = (SOURCE_ID, CLIENT, LEDGER, COMPANY, FISC_YEAR, DOCUMENT, ITEM)
```

Khóa này là hợp đồng của **bảng lab**, không phải định nghĩa khóa cho mọi bảng FI hoặc CDS. Trạng thái, kỳ, tiền và chi phí là thuộc tính có thể thay đổi, không được thêm vào khóa để biến update thành insert. Đặc biệt, dùng `(DOCUMENT, ITEM)` sẽ làm nhiều dòng `000010/001` đè lẫn nhau.

Trong đối soát theo currency, đặt `CONTRIBUTION = AMOUNT - COST`. Đây là số kiểm tra do bài định nghĩa, không phải lợi nhuận đã được chuẩn hóa kế toán. Không đổi dấu số âm thành dương, không loại dòng giá trị 0 và không lấy tỷ giá tùy ý để tạo một tổng đa tiền tệ.

### 2.2. Snapshot S1: danh tính của từng dòng

Bảng dưới mô tả tập rộng để người học nhìn thấy cả dòng bẫy. **Nguồn đúng `SRC_TXN_AB_V1` chỉ chứa r01–r15.** Nguồn sai `SRC_TXN_ALL_V1` chứa thêm r16–r17. Tất cả dòng đều là synthetic.

| Nhãn | SOURCE_ID | CLIENT | LEDGER | COMPANY | FISC_YEAR | DOCUMENT | ITEM |
|---|---|---|---|---|---|---|---|
| r01 | ERP1 | 100 | 0L | A100 | 2026 | 000010 | 001 |
| r02 | ERP1 | 100 | 0L | A100 | 2026 | 000010 | 002 |
| r03 | ERP1 | 100 | 0L | A100 | 2026 | 000011 | 001 |
| r04 | ERP1 | 100 | 0L | A100 | 2026 | 000012 | 001 |
| r05 | ERP1 | 100 | 0L | A100 | 2026 | 000013 | 001 |
| r06 | ERP1 | 100 | 0L | A100 | 2026 | 000014 | 001 |
| r07 | ERP1 | 100 | 0L | B200 | 2026 | 000010 | 001 |
| r08 | ERP1 | 100 | 0L | B200 | 2026 | 000015 | 001 |
| r09 | ERP1 | 100 | 0L | B200 | 2026 | 000016 | 001 |
| r10 | ERP1 | 100 | 0L | A100 | 2025 | 000010 | 001 |
| r11 | ERP1 | 200 | 0L | A100 | 2026 | 000010 | 001 |
| r12 | ERP2 | 100 | 0L | A100 | 2026 | 000010 | 001 |
| r13 | ERP1 | 100 | 2L | A100 | 2026 | 000010 | 001 |
| r14 | ERP1 | 100 | 0L | A100 | 2026 | 000017 | 001 |
| r15 | ERP1 | 100 | 0L | B200 | 2026 | 000018 | 001 |
| r16 | ERP1 | 100 | 0L | C300 | 2026 | 000019 | 001 |
| r17 | ERP1 | 100 | 0L | C300 | 2026 | 000020 | 001 |

### 2.3. Snapshot S1: thuộc tính và giá trị

Mỗi dòng ở đây nối một-một với bảng danh tính bằng nhãn tài liệu. Dấu chấm là dấu thập phân; mọi giá trị có đúng hai chữ số lẻ.

| Nhãn | PERIOD | STATE | CURRENCY | AMOUNT | COST |
|---|---|---|---|---:|---:|
| r01 | 12 | POSTED | USD | 120.00 | 80.00 |
| r02 | 12 | POSTED | USD | 80.00 | 50.00 |
| r03 | 12 | POSTED | USD | -20.00 | -12.00 |
| r04 | 12 | POSTED | USD | 0.00 | 0.00 |
| r05 | 12 | DRAFT | USD | 70.00 | 40.00 |
| r06 | 11 | POSTED | USD | 90.00 | 60.00 |
| r07 | 12 | POSTED | USD | 150.00 | 100.00 |
| r08 | 12 | POSTED | USD | 50.00 | 30.00 |
| r09 | 12 | POSTED | USD | -10.00 | -6.00 |
| r10 | 12 | POSTED | USD | 33.00 | 22.00 |
| r11 | 12 | POSTED | USD | 40.00 | 25.00 |
| r12 | 12 | POSTED | USD | 60.00 | 35.00 |
| r13 | 12 | POSTED | USD | 25.00 | 15.00 |
| r14 | 12 | POSTED | EUR | 100.00 | 70.00 |
| r15 | 12 | POSTED | EUR | 200.00 | 140.00 |
| r16 | 12 | POSTED | USD | 30.00 | 20.00 |
| r17 | 12 | POSTED | USD | -30.00 | -20.00 |

Các dòng được cố ý bố trí để đánh lừa kiểm tra đơn giản:

- r01/r02: cùng chứng từ nhưng khác item; không được khử một dòng là trùng.
- r01/r07/r10/r11/r12/r13: cùng `DOCUMENT/ITEM`, lần lượt khác company, năm, client, nguồn gốc hoặc ledger. Khóa rút gọn gây mất dữ liệu.
- r03/r09: dấu âm là dữ liệu hợp lệ. Một dòng âm không phải lệnh xóa kỹ thuật.
- r04: giá trị 0 vẫn có danh tính và vẫn tham gia kiểm tra số dòng.
- r05/r06/r10–r13: đúng phạm vi ingestion nhưng không thuộc lát cắt báo cáo đang xét.
- r14/r15: cùng tập nạp nhưng khác currency; phải đối soát riêng.
- r16/r17: ngoài phạm vi ingestion, nhưng bù trừ hoàn toàn cả AMOUNT lẫn COST. Tổng tiền không phát hiện được nguồn sai.

## 3. Chốt hai loại phạm vi, không nhập làm một

### 3.1. Phạm vi raw ingestion

Bản chép raw phải tương đương nguồn AB đúng tại cùng mốc kiểm tra: 15 dòng S1, không mất cột, không thiếu khóa, không thêm C300. Tất cả client, ledger, năm và trạng thái có trong object AB đều giữ nguyên. Phải kiểm soát quyền tiếp cận raw phù hợp với phạm vi rộng đó.

Không dùng yêu cầu “báo cáo tháng 12 chỉ cần POSTED” để tự loại DRAFT hoặc kỳ 11 khỏi vùng raw. Ngược lại, cũng không dùng lý do “raw thì lấy hết” để chọn object ALL có C300 chưa được duyệt. Ranh giới raw là **hợp đồng đã thống nhất**, không phải mặc định luôn rộng nhất hoặc hẹp nhất.

### 3.2. Phạm vi tiêu thụ dùng để kiểm tra nghiệp vụ

Lát cắt báo cáo tổng hợp trong bài có điều kiện rõ ràng:

```text
SOURCE_ID = ERP1
AND CLIENT = 100
AND LEDGER = 0L
AND FISC_YEAR = 2026
AND PERIOD = 12
AND STATE = POSTED
AND COMPANY IN (A100, B200)
```

Các kết quả dự kiến S1:

| Lát cắt | Currency | Số dòng | AMOUNT | COST | CONTRIBUTION |
|---|---|---:|---:|---:|---:|
| Raw AB, không áp filter báo cáo | USD | 13 | 688.00 | 439.00 | 249.00 |
| Raw AB, không áp filter báo cáo | EUR | 2 | 300.00 | 210.00 | 90.00 |
| Báo cáo A100 | USD | 4 | 180.00 | 118.00 | 62.00 |
| Báo cáo B200 | USD | 3 | 190.00 | 124.00 | 66.00 |
| Báo cáo AB | USD | 7 | 370.00 | 242.00 | 128.00 |
| Báo cáo A100 | EUR | 1 | 100.00 | 70.00 | 30.00 |
| Báo cáo B200 | EUR | 1 | 200.00 | 140.00 | 60.00 |
| Báo cáo AB | EUR | 2 | 300.00 | 210.00 | 90.00 |

Ví dụ tự tính: A100/USD = `120 + 80 - 20 + 0 = 180`; COST = `80 + 50 - 12 + 0 = 118`; CONTRIBUTION = `62`. Raw USD = A100/USD `180` + B200/USD `190` + các dòng r05/r06/r10/r11/r12/r13 `318` = `688`.

Người đọc A100 chỉ được xem A100 theo chính sách lớp tiêu thụ. Người đọc AB được xem A100/B200 nếu đã được duyệt. **Cấu hình flow không phải bằng chứng rằng chính sách đó đã được thiết lập.** Không chứng minh phân quyền bằng filter do người dùng tự chọn hoặc bằng một lần preview dưới tài khoản kỹ thuật rộng quyền.

## 4. Walkthrough thiết kế từ source đến target

Tên mục có thể thay đổi theo phiên bản giao diện. Khi nhãn không khớp tenant thật, tìm theo chức năng và tài liệu hiện hành, không bấm thử các tùy chọn phá hủy. Mỗi bước dưới đây tạo một **dòng bằng chứng thiết kế dự kiến**, không tạo tài nguyên thật.

### 4.1. Xác nhận người thao tác và mở flow

Bắt đầu từ Data Builder, chọn `SP_TXN_LAB`, mở chức năng tạo Replication Flow mới. Phân tách người thiết kế với người vận hành: quyền sửa object không tự chứng minh quyền run hoặc schedule. Tài liệu SAP mô tả quyền scoped theo space và vòng đời Save → Deploy → Run trong [Creating a Replication Flow](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Acquiring-and-Preparing-Data-in-the-Data-Builder/creating-a-replication-flow-25e2bd7.md).

Ở ca mô phỏng, ghi `designer_authorization=NOT_VERIFIED` và `operator_authorization=NOT_VERIFIED`. Không đổi thành “đã đủ quyền” chỉ vì bài đã liệt kê tên các vai trò. Nếu lab thật không cho tạo flow trong space, ghi thiếu quyền/chức năng và chuyển cho người quản trị theo quy trình; không đề nghị dùng tài khoản đặc quyền dùng chung.

### 4.2. Chọn source đúng object

Trên thiết kế, chọn source SAP Datasphere, xác nhận container là space hiện tại, rồi chọn đúng `SRC_TXN_AB_V1`. Chỉ thêm **một** object. Đọc lại technical name sau khi thêm; nhãn “Giao dịch lab” có thể giống nhau giữa AB và ALL.

Với Datasphere source, SAP yêu cầu local table đã deploy và có primary key; container được xác định theo space hiện hành. Thao tác lựa chọn connection/container/object được mô tả trong [Add the Source for a Replication Flow](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Acquiring-and-Preparing-Data-in-the-Data-Builder/add-the-source-for-a-replication-flow-7496380.md).

Điểm dừng thiết kế:

1. Nếu chỉ thấy `SRC_TXN_ALL_V1`, không thay thế bằng object rộng hơn cho tiện.
2. Nếu metadata không có đủ khóa bảy thành phần, không tự chọn thêm cột tiền vào khóa.
3. Nếu source table chưa bật Delta Capture phù hợp, chưa được kết luận có thể dùng Initial and Delta.
4. Nếu source có nhiều dòng hơn fixture, phải xác minh phiên bản dataset; không sửa expected total để “khớp hệ thống”.

Phiếu ghi nhận dự kiến:

```yaml
source_selection:
  type: SAP_DATASPHERE_LOCAL_TABLE
  container: SP_TXN_LAB
  technical_object: SRC_TXN_AB_V1
  selected_object_count: 1
  fixture_revision: S1
  expected_initial_rows: 15
  delta_capture_precondition: REQUIRED_NOT_OBSERVED
  object_filters: NONE
  decision: DESIGN_ACCEPTED
```

### 4.3. Chọn target và bảo vệ bảng có sẵn

Chọn local repository SAP Datasphere làm đích trong cùng space; đặt technical target object dự kiến `RAW_TXN_AB_V1`. Ca này **không** dùng Map to Existing Target Object. Theo SAP, container local target là space hiện tại và local table mới thường được tạo khi deploy; dùng bảng có sẵn là lựa chọn riêng. Xem [SAP Datasphere Targets for Replication Flows](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Acquiring-and-Preparing-Data-in-the-Data-Builder/sap-datasphere-targets-for-replication-flows-12c45eb.md).

Tên target mới phải khác source; không ghi ngược vào bảng nguồn. Nếu tên dự kiến đã tồn tại, coi đó là xung đột sở hữu/phiên bản, không tự xóa hoặc chiếm dụng. “Bảng chỉ có vài dòng mẫu” chưa phải quyền xóa dữ liệu của người khác.

Đích mới/rỗng: ghi `existing_content=NOT_APPLICABLE`. Không dùng Delete All Before Loading để chữa tổng sai. Với database target có dữ liệu, bật tùy chọn này xóa nội dung; không bật có thể UPSERT. Xem [Configure the Run Settings](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Acquiring-and-Preparing-Data-in-the-Data-Builder/configure-the-run-settings-of-a-replication-flow-3f5ba0c.md).

### 4.4. Rà mapping bằng hợp đồng, không bằng mắt nhìn tên gần giống

Đọc metadata source và target cạnh nhau. Ca này yêu cầu 12 cột một-một, không projection tính toán, không đổi tên logic và không bỏ cột. Phân biệt business name với technical name; dùng technical name trong mapping manifest.

| Nhóm | Mapping dự kiến | Kiểm tra bắt buộc |
|---|---|---|
| Khóa | Bảy cột của K giữ nguyên | Đủ cột, đúng thứ tự hợp đồng, không null, không rút gọn |
| Kỳ/trạng thái | PERIOD → PERIOD; STATE → STATE | Giữ r05 DRAFT và r06 kỳ 11 |
| Tiền tệ | CURRENCY → CURRENCY | Không thay EUR thành USD |
| Giá trị | AMOUNT → AMOUNT; COST → COST | Giữ scale 2, dấu âm và số 0 |
| Cột tài liệu | Không nạp nhãn r01… | Nhãn chỉ giúp đối chiếu fixture |
| Cột dẫn xuất | Không tạo CONTRIBUTION ở flow này | Tính ngoài flow để kiểm chứng, tránh đổi grain |

Đích HANA của ca học tập cần kiểu chuỗi đủ dài và số thập phân chính xác, chẳng hạn `DECIMAL(15,2)` cho AMOUNT/COST theo kích thước fixture. Đây là **thiết kế dữ liệu của bài**, không phải khuyến nghị rằng mọi số tiền SAP đều dùng precision/scale đó. Khi thay bằng metadata thật, giữ chính xác miền giá trị và đánh giá nguy cơ tràn, làm tròn hoặc mất số 0 đầu.

Không bật Skip Unmapped Columns để bỏ qua khóa hoặc cột tiền còn thiếu. SAP phân biệt cột target không có nguồn và giới hạn việc bỏ qua một số loại cột; metadata target cũng không được sửa tùy tiện khi flow đang chạy. Xem [Add the Target for a Replication Flow](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Acquiring-and-Preparing-Data-in-the-Data-Builder/add-the-target-for-a-replication-flow-ab490fb.md).

### 4.5. Chọn load type, chế độ delta và nhịp kiểm tra

Thiết kế chọn Initial and Delta để có baseline S1 rồi đồng bộ sang S2. Không dùng Delta Only cho đích rỗng cần đủ snapshot.

Chọn On Delta Interval, dự kiến 10 phút; không thêm schedule. Khác với At Scheduled Time xử lý delta có sẵn rồi kết thúc, đây là tác vụ dài hạn. Khoảng tiếp theo bắt đầu sau khi lần trước hoàn tất, không phải SLA. Xem [run settings của SAP](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Acquiring-and-Preparing-Data-in-the-Data-Builder/configure-the-run-settings-of-a-replication-flow-3f5ba0c.md).

Thông số 10 phút trong manifest chỉ là đề xuất. Trong tenant thật, việc sửa Run Settings còn phụ thuộc flow đã deploy thành công và quyền vận hành tương ứng theo tài liệu; bài không tuyên bố đã lưu thông số runtime này.

Ví dụ **giả định**: lần trước xong 09:03 UTC, nhịp 10 phút thì lần kế tiếp dự kiến 09:13 UTC. Không phải lịch đã tạo.

### 4.6. Chốt tài nguyên ở mức thiết kế

Không lấy 15 dòng fixture để suy throughput production. Với ca nhỏ, **không tự tăng thread limit hoặc parallel delta**. Ghi nhận cấu hình hiện hành là chưa quan sát, giữ quyết định tuning ở trạng thái chưa yêu cầu. Các tùy chọn thread không phải lúc nào cũng hiện cho mọi source; không mang thiết lập dành cho SLT/CDS sang local-table source.

Bản kế hoạch tài nguyên của bài dùng các câu hỏi, không bịa một mức RAM hay số worker chuẩn SAP:

| Vùng cần quan sát khi triển khai có phép | Câu hỏi trước khi chấp nhận | Nếu chưa có dữ kiện |
|---|---|---|
| Nguồn | Initial read và capture thay đổi có ảnh hưởng tác vụ nguồn không? | Chưa duyệt tải production |
| Data integration | Có nhiều flow cùng tranh tài nguyên hoặc kết nối không? | Chưa chọn cửa sổ chạy chính thức |
| Target HANA | Đủ storage cho target, delta state và các đối tượng liên quan không? | Chưa duyệt dung lượng |
| Thời gian | Baseline xong khi nào; delta còn tồn bao lâu? | Không hứa SLA từ interval |
| Vận hành | Ai theo dõi, ai được pause/resume, lúc nào cần xử lý sự cố? | Chưa cho vận hành không giám sát |
| Chi phí | Chế độ chạy và tài nguyên có nằm trong ngân sách tenant không? | Không báo giá từ fixture |

SAP lưu ý nên phân bố thời điểm tác vụ để tránh cạnh tranh tài nguyên trong [Monitoring Flows](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/monitoring-flows-b661ea0.md). Đó là lý do cần xem workload thực, không phải lý do tự ý đổi cấu hình tenant. Tối ưu tải lớn, partition và sizing chi tiết nằm ngoài ca tạo flow đầu tiên.

### 4.7. Phân biệt Save, Deploy và Run

Trong walkthrough, thứ tự thao tác **dự kiến cho lab đã được phép** là rà thiết kế → Save → Deploy → kiểm tra deployment → Run → theo dõi → đối soát. Nhưng bài này dừng ở thiết kế và oracle, không bấm bất kỳ bước ghi nào vào SAP.

Ba bằng chứng khác nhau:

- **Design evidence:** source, mapping, target và load settings đã được mô tả, phiên bản nào đã được rà.
- **Deployment evidence:** runtime object của đúng phiên bản đã deploy được hay chưa.
- **Run/data evidence:** đúng run đã xử lý gì và target tương đương nguồn ở mốc nào.

Không điền run ID từ technical flow name; không ghi “deploy thành công” từ một tệp manifest tự soạn; không ghi “dữ liệu đúng” từ việc đã deploy. Khi chưa thực hiện, ghi `NOT_EXECUTED`, không ghi thời gian hoặc trạng thái thành công giả.

## 5. Bộ manifest dự kiến trước khi vận hành

Đây là **mẫu hồ sơ do bài tự định nghĩa**, không phải schema JSON/YAML API của SAP, không import vào tenant. Một tài liệu thiết kế có thể dùng cách trình bày khác miễn giữ nguyên quyết định và khả năng truy vết.

```yaml
replication_plan:
  plan_id: RF-LAB-AB-01
  dataset_revision: S1-to-S2
  environment: SYNTHETIC_DESIGN_ONLY
  space: SP_TXN_LAB
  storage_family: STANDARD_SPACE_HANA_LOCAL_TABLE
  flow_technical_name: RF_TXN_AB_RAW_V1
  source_object: SRC_TXN_AB_V1
  target_object: RAW_TXN_AB_V1
  object_count: 1
  source_row_filters: NONE
  ingestion_companies: [A100, B200]
  key_columns:
    - SOURCE_ID
    - CLIENT
    - LEDGER
    - COMPANY
    - FISC_YEAR
    - DOCUMENT
    - ITEM
  mapping_contract: IDENTITY_12_COLUMNS
  amount_cost_semantics: SIGNED_DECIMAL_SCALE_2_PER_CURRENCY
  load_type: INITIAL_AND_DELTA
  delta_load_run: ON_DELTA_INTERVAL
  proposed_interval_minutes: 10
  target_strategy: NEW_DEDICATED_LOCAL_TABLE
  delete_existing_content_approval: NONE
  resource_tuning: NO_CHANGE_PLANNED
  source_delta_capture: REQUIRED_NOT_OBSERVED
  real_sap_actions: NOT_EXECUTED
```

Phiếu thực thi phải tách riêng để không biến mong muốn thành kết quả:

```yaml
runtime_evidence:
  plan_id: RF-LAB-AB-01
  observed_tenant: NOT_OBSERVED
  observed_space: NOT_OBSERVED
  deployed_revision: NOT_EXECUTED
  deployment_result: NOT_EXECUTED
  run_id: NOT_EXECUTED
  run_status: NOT_EXECUTED
  object_status: NOT_EXECUTED
  source_cutoff_utc: NOT_OBSERVED
  target_observed_utc: NOT_OBSERVED
  runtime_rows_or_metrics: NOT_OBSERVED
  business_acceptance: NOT_EVALUATED_ON_SAP
  synthetic_oracle_expected: PASS_IF_ALL_ASSERTIONS_HOLD
```

Tối thiểu người rà phải trả lời được: **manifest nào đi với object nào, phiên bản nào, run nào, snapshot nào, người đọc nào và kết quả nào**. Nếu sau này thay source ALL bằng AB mà giữ cùng tên flow, lịch sử quyết định và phiên bản phải chỉ rõ thay đổi; không thể chỉ lưu ảnh tên flow.

## 6. Nghiệm thu initial load: kiểm raw trước, KPI sau

### 6.1. Bộ kiểm bắt buộc cho snapshot S1

1. **Đúng danh tính cấu hình:** flow, source, target và space khớp manifest; đúng một object.
2. **Đúng lược đồ:** đủ 12 cột, không cột khóa null, định dạng và precision/scale giữ được dữ liệu fixture.
3. **Không trùng khóa đầy đủ:** 15 dòng, 15 khóa khác nhau trong nguồn AB và target.
4. **Đúng tập khóa:** không khóa thiếu, không khóa thừa; r16/r17 không xuất hiện.
5. **Đúng nội dung mỗi khóa:** từng cột khớp, không chỉ AMOUNT; r02 phải có ITEM `002`, không đổi thành `001`.
6. **Đúng tổng theo currency:** USD 13 dòng, 688.00/439.00; EUR 2 dòng, 300.00/210.00.
7. **Đúng lát cắt nghiệp vụ:** POSTED/kỳ/năm/client/ledger/source/company theo hợp đồng, không filter dựa trên dấu tiền.
8. **Đúng thời điểm:** source reference và target evidence cùng cut-off có thể giải thích; chưa chạy thật thì để NOT_OBSERVED.

Công thức chấp nhận raw tại mốc T:

```text
ACCEPT_RAW(T) =
  identity_matches
  AND schema_matches
  AND no_duplicate_full_key
  AND source_keys(T) = target_keys(T)
  AND every_payload_equal_at_same_key(T)
  AND no_forbidden_company
  AND temporal_reference_is_valid
```

Kiểm đếm và tổng tiền là chỉ báo phụ trợ hữu ích, không thay thế các mệnh đề trên. Nếu cùng một khóa xuất hiện hai lần trong kết quả đọc, dừng trước khi `Map` hoặc `GROUP BY` làm mất dấu vết; không để thao tác khử trùng trong công cụ kiểm che lỗi nguồn/đích.

### 6.2. Nguồn sai nhưng tổng vẫn đúng

Giả sử một thiết kế sai chọn `SRC_TXN_ALL_V1`. Target có 17 dòng; USD vẫn 688.00/439.00 vì r16/r17 triệt tiêu nhau. Cả CONTRIBUTION/USD cũng vẫn 249.00. Kết luận “tổng khớp nên chọn source đúng” là sai.

Kết quả phải là **FAIL_SCOPE**: có hai khóa C300 không thuộc hợp đồng và có thêm hai dòng. Lỗi này liên quan quyền xử lý/phạm vi dữ liệu, không chỉ sai biểu đồ. Không chữa bằng cách giấu C300 ở dashboard trong khi tiếp tục giữ chúng ở raw ngoài phạm vi đã được duyệt.

### 6.3. Không gộp hai currency để làm con số duy nhất

`688 + 300 = 988` là phép cộng số học nhưng không phải một tổng tiền có đơn vị hợp lệ. Nếu bảng kiểm chỉ có cột “Total Amount = 988”, người rà mất khả năng nhận ra một dòng EUR bị đổi nhầm sang USD. Hãy giữ currency trong group và gắn đơn vị vào từng số.

## 7. Delta S1 → S2: ca count và tổng đều không đổi

### 7.1. Ba thay đổi độc lập ở ba khóa

Bài mô phỏng một đợt thay đổi sau baseline. Thứ tự E01/E02/E03 chỉ là thứ tự fixture, không phải lời khẳng định về định dạng hay thứ tự thông điệp CDC của SAP.

| Sự kiện | Thay đổi nguồn kỳ vọng | Chênh AMOUNT/USD | Chênh COST/USD | Chênh số dòng |
|---|---|---:|---:|---:|
| E01 | Update r02: 80.00/50.00 → 100.00/60.00, giữ nguyên K | +20.00 | +10.00 | 0 |
| E02 | Delete kỹ thuật khóa r03 trong dataset lab | +20.00 | +12.00 | -1 |
| E03 | Insert r18: A100, chứng từ 000021/item 001, -40.00/-22.00 | -40.00 | -22.00 | +1 |
| Tổng hiệu ứng | Ba khóa khác nhau | 0.00 | 0.00 | 0 |

Định nghĩa đầy đủ r18:

```text
SOURCE_ID=ERP1, CLIENT=100, LEDGER=0L, COMPANY=A100,
FISC_YEAR=2026, DOCUMENT=000021, ITEM=001, PERIOD=12,
STATE=POSTED, CURRENCY=USD, AMOUNT=-40.00, COST=-22.00
```

Delete E02 chỉ nhằm kiểm tra cơ chế xóa kỹ thuật của tập synthetic. Nó **không** khuyến nghị xóa chứng từ đã ghi sổ trong hệ thống kế toán thật. Với nguồn nghiệp vụ thật, cách hủy/đảo chứng từ và cách biểu diễn delete phải theo thiết kế được chủ dữ liệu phê duyệt.

### 7.2. Trạng thái S2 đúng

Raw S2 vẫn có 15 dòng. Trong đó r02 chỉ có **một** phiên bản 100.00/60.00; r03 không còn; r18 có mặt. Các dòng khác không đổi. Tất cả tổng trong bảng kiểm S1 ở phần 3 vẫn giữ nguyên tại S2, kể cả lát cắt A100/USD: `120 + 100 + 0 - 40 = 180`, COST `80 + 60 + 0 - 22 = 118`.

Điều này tạo một phép thử mạnh: một target hoàn toàn đứng yên ở S1 vẫn qua được kiểm count và tổng theo company/currency. Nó thất bại ở ba kiểm tra chi tiết:

- Thiếu khóa r18 so với nguồn S2.
- Thừa khóa r03 so với nguồn S2.
- Cùng khóa r02 nhưng thuộc tính AMOUNT/COST còn cũ.

Không dùng `last_run_start` mới hơn để kết luận S2 đã được chép. Một run có thể mới nhưng xử lý sai object, chưa qua phần delta cần kiểm hoặc không cùng mốc tham chiếu.

### 7.3. Retry không có nghĩa append thêm snapshot

Bản chép trạng thái hiện tại không phải nhật ký gồm S1 nối S2. Nếu ghép hai snapshot, tập có 30 dòng nhưng chỉ 16 khóa khác nhau; 14 khóa bị lặp. Tổng USD tăng thành 1376.00/878.00, EUR thành 600.00/420.00. Có thể mất dấu cả r03 đã xóa và phiên bản cũ r02.

Oracle dưới đây dùng phép đặt phiên bản mới theo khóa và xóa theo khóa. Phát lại **cùng ba sự kiện cuối trạng thái này** không đổi kết quả S2. Đó là tính chất của thuật toán fixture, **không phải chứng nhận exactly-once, ordering hoặc checkpoint cho SAP runtime**. Khi có sự cố thật, phải dựa vào run/object log, state và dữ liệu đích, không tự append lại toàn bộ batch.

## 8. Oracle synthetic tự chứa, chỉ đọc hằng dữ liệu

Mã này có thể đọc để tự tính hoặc chạy trong một JavaScript runtime được cho phép, không cần thư viện. Nó không kết nối tenant, không đọc credentials và không gọi hệ thống ngoài. Giá trị tiền được chuyển thành integer cents bằng BigInt để tránh sai số số thực. Giới hạn: chỉ chấp nhận định dạng hai chữ số lẻ như fixture, không mô phỏng toàn bộ type conversion của SAP.

`expectedS2` được đặc tả từ snapshot mong đợi, không được lấy bằng chính hàm apply dùng cho target. Mục tiêu là tránh một thuật toán sai vừa tạo expected vừa tạo actual rồi tự báo khớp.

```javascript
// Synthetic oracle only. No SAP, HTTP, filesystem, deployment or flow execution.
const columns = [
  'SOURCE_ID','CLIENT','LEDGER','COMPANY','FISC_YEAR','DOCUMENT','ITEM',
  'PERIOD','STATE','CURRENCY','AMOUNT','COST'
];
const keyColumns = columns.slice(0, 7);
const rawRows = [
  ['r01','ERP1','100','0L','A100','2026','000010','001','12','POSTED','USD','120.00','80.00'],
  ['r02','ERP1','100','0L','A100','2026','000010','002','12','POSTED','USD','80.00','50.00'],
  ['r03','ERP1','100','0L','A100','2026','000011','001','12','POSTED','USD','-20.00','-12.00'],
  ['r04','ERP1','100','0L','A100','2026','000012','001','12','POSTED','USD','0.00','0.00'],
  ['r05','ERP1','100','0L','A100','2026','000013','001','12','DRAFT','USD','70.00','40.00'],
  ['r06','ERP1','100','0L','A100','2026','000014','001','11','POSTED','USD','90.00','60.00'],
  ['r07','ERP1','100','0L','B200','2026','000010','001','12','POSTED','USD','150.00','100.00'],
  ['r08','ERP1','100','0L','B200','2026','000015','001','12','POSTED','USD','50.00','30.00'],
  ['r09','ERP1','100','0L','B200','2026','000016','001','12','POSTED','USD','-10.00','-6.00'],
  ['r10','ERP1','100','0L','A100','2025','000010','001','12','POSTED','USD','33.00','22.00'],
  ['r11','ERP1','200','0L','A100','2026','000010','001','12','POSTED','USD','40.00','25.00'],
  ['r12','ERP2','100','0L','A100','2026','000010','001','12','POSTED','USD','60.00','35.00'],
  ['r13','ERP1','100','2L','A100','2026','000010','001','12','POSTED','USD','25.00','15.00'],
  ['r14','ERP1','100','0L','A100','2026','000017','001','12','POSTED','EUR','100.00','70.00'],
  ['r15','ERP1','100','0L','B200','2026','000018','001','12','POSTED','EUR','200.00','140.00'],
  ['r16','ERP1','100','0L','C300','2026','000019','001','12','POSTED','USD','30.00','20.00'],
  ['r17','ERP1','100','0L','C300','2026','000020','001','12','POSTED','USD','-30.00','-20.00']
];
function row(values) {
  if (values.length !== columns.length + 1) throw new Error('Bad fixture width');
  const [id, ...payload] = values;
  return {id, ...Object.fromEntries(columns.map((c, i) => [c, payload[i]]))};
}
const allS1 = rawRows.map(row);
const sourceS1 = allS1.filter(r => ['A100','B200'].includes(r.COMPANY));
const original02 = sourceS1.find(r => r.id === 'r02');
const original03 = sourceS1.find(r => r.id === 'r03');
const revised02 = {...original02, AMOUNT:'100.00', COST:'60.00'};
const added18 = row([
  'r18','ERP1','100','0L','A100','2026','000021','001',
  '12','POSTED','USD','-40.00','-22.00'
]);
const expectedS2 = sourceS1
  .filter(r => r.id !== 'r03')
  .map(r => r.id === 'r02' ? {...r, AMOUNT:'100.00', COST:'60.00'} : {...r})
  .concat([{...added18}]);
const events = [
  {id:'E01', op:'U', value:revised02},
  {id:'E02', op:'D', value:original03},
  {id:'E03', op:'I', value:added18}
];
function key(r) {
  if (keyColumns.some(c => typeof r[c] !== 'string' || r[c] === '')) {
    throw new Error('Missing key component');
  }
  return JSON.stringify(keyColumns.map(c => r[c]));
}
function cents(v) {
  if (!/^-?\d+\.\d{2}$/.test(v)) throw new Error('Bad decimal: ' + v);
  const negative = v.startsWith('-');
  const [whole, fraction] = v.replace(/^-/, '').split('.');
  const n = BigInt(whole) * 100n + BigInt(fraction);
  return negative ? -n : n;
}
function money(n) {
  const sign = n < 0n ? '-' : '';
  const a = n < 0n ? -n : n;
  return sign + a / 100n + '.' + (a % 100n).toString().padStart(2, '0');
}
function controls(rows) {
  const groups = new Map();
  for (const r of rows) {
    const g = groups.get(r.CURRENCY) || {n:0, amount:0n, cost:0n};
    g.n++; g.amount += cents(r.AMOUNT); g.cost += cents(r.COST);
    groups.set(r.CURRENCY, g);
  }
  return Object.fromEntries([...groups].sort(([a], [b]) => a.localeCompare(b))
    .map(([currency, g]) => [currency, {
      n:g.n, amount:money(g.amount), cost:money(g.cost),
      contribution:money(g.amount - g.cost)
    }]));
}
function businessSlice(rows, companies = ['A100','B200']) {
  return rows.filter(r => r.SOURCE_ID === 'ERP1' && r.CLIENT === '100'
    && r.LEDGER === '0L' && r.FISC_YEAR === '2026' && r.PERIOD === '12'
    && r.STATE === 'POSTED' && companies.includes(r.COMPANY));
}
function duplicateKeys(rows) {
  const counts = new Map();
  for (const r of rows) counts.set(key(r), (counts.get(key(r)) || 0) + 1);
  return [...counts].filter(([, n]) => n > 1).map(([k]) => k);
}
function compare(expected, actual) {
  if (duplicateKeys(expected).length) throw new Error('Expected has duplicate keys');
  const e = new Map(expected.map(r => [key(r), r]));
  const a = new Map(actual.map(r => [key(r), r]));
  const duplicate = duplicateKeys(actual);
  const missing = [...e.keys()].filter(k => !a.has(k));
  const extra = [...a.keys()].filter(k => !e.has(k));
  const changed = [...e.keys()].filter(k => a.has(k)
    && columns.some(c => e.get(k)[c] !== a.get(k)[c]));
  const forbidden = actual.filter(r => !['A100','B200'].includes(r.COMPANY));
  return {
    pass: !duplicate.length && !missing.length && !extra.length
      && !changed.length && !forbidden.length,
    duplicate:duplicate.length, missing:missing.length, extra:extra.length,
    changed:changed.length, forbidden:forbidden.length
  };
}
function applySyntheticBatch(snapshot, batch) {
  if (duplicateKeys(snapshot).length) throw new Error('Duplicate input snapshot');
  const target = new Map(snapshot.map(r => [key(r), {...r}]));
  for (const e of batch) {
    // Deliberate fixture semantics: I/U are final-state upserts by full key.
    // A repeated delete is a no-op. This is NOT SAP's wire protocol.
    if (e.op === 'D') target.delete(key(e.value));
    else if (e.op === 'I' || e.op === 'U') target.set(key(e.value), {...e.value});
    else throw new Error('Unknown fixture operation');
  }
  return [...target.values()];
}
function assert(condition, label) {
  if (!condition) throw new Error('Assertion failed: ' + label);
}
const targetS2 = applySyntheticBatch(sourceS1, events);
const targetAfterRetry = applySyntheticBatch(targetS2, events);
const stale = compare(expectedS2, sourceS1);
const appended = compare(expectedS2, sourceS1.concat(expectedS2));
const wrongScope = compare(sourceS1, allS1);
assert(sourceS1.length === 15 && expectedS2.length === 15, 'snapshot row counts');
assert(compare(sourceS1, sourceS1.map(r => ({...r}))).pass, 'initial copy');
assert(compare(expectedS2, targetS2).pass, 'delta final state');
assert(compare(expectedS2, targetAfterRetry).pass, 'synthetic replay');
assert(JSON.stringify(controls(sourceS1)) === JSON.stringify(controls(expectedS2)),
  'same raw totals despite changed contents');
assert(JSON.stringify(controls(businessSlice(sourceS1)))
  === JSON.stringify(controls(businessSlice(expectedS2))), 'same business totals');
assert(!stale.pass && stale.missing === 1 && stale.extra === 1 && stale.changed === 1,
  'stale snapshot rejected');
assert(!appended.pass && appended.duplicate === 14 && appended.extra === 1,
  'snapshot append rejected');
assert(!wrongScope.pass && wrongScope.extra === 2 && wrongScope.forbidden === 2,
  'forbidden company rejected');
console.log(JSON.stringify({
  rawS1:controls(sourceS1), businessAB:controls(businessSlice(sourceS1)),
  businessA:controls(businessSlice(sourceS1, ['A100'])),
  businessB:controls(businessSlice(sourceS1, ['B200'])),
  stale, appended, wrongScope,
  delta:compare(expectedS2, targetS2), retry:compare(expectedS2, targetAfterRetry)
}, null, 2));
```

### Kết quả mong đợi để tự đối chiếu

Đây là expected output của thuật toán synthetic, **không phải log SAP**:

| Kiểm tra | Kết quả dự kiến |
|---|---|
| rawS1 | EUR: n=2, 300.00/210.00/90.00; USD: n=13, 688.00/439.00/249.00 |
| businessAB | EUR: n=2, 300.00/210.00/90.00; USD: n=7, 370.00/242.00/128.00 |
| businessA | EUR: n=1, 100.00/70.00/30.00; USD: n=4, 180.00/118.00/62.00 |
| businessB | EUR: n=1, 200.00/140.00/60.00; USD: n=3, 190.00/124.00/66.00 |
| stale | pass=false, duplicate=0, missing=1, extra=1, changed=1, forbidden=0 |
| appended | pass=false, duplicate=14, missing=0, extra=1, changed=0, forbidden=0 |
| wrongScope | pass=false, duplicate=0, missing=0, extra=2, changed=0, forbidden=2 |
| delta và retry | pass=true, mọi bộ đếm sai khác bằng 0 |

Ở bảng kết quả, ba số tiền viết theo thứ tự AMOUNT/COST/CONTRIBUTION. Mã kiểm không xác minh quyền người dùng, cut-off runtime, source capture hay cấu hình tenant. `pass=true` của oracle không được điền vào cột `business_acceptance` của một SAP run chưa tồn tại.

## 9. Theo dõi flow mà không nhầm trạng thái với tính đúng

Trong triển khai được phép, từ khu vực Monitoring/Data Integration/Flows, chọn đúng space và flow rồi vào run details. SAP tách danh sách flow, chi tiết run, messages và metrics; thông tin tổng hợp có thể chưa cập nhật ngay. Tài liệu cũng nêu metrics không luôn sẵn cho mọi run/tình huống. Xem [Monitoring Flows](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/monitoring-flows-b661ea0.md).

Trong ca này, bảng sau chỉ định **cần thu gì**, không tuyên bố đã thu được:

| Tầng bằng chứng | Cần gắn với danh tính nào | Câu hỏi được trả lời | Chưa chứng minh được |
|---|---|---|---|
| Flow design/deploy | Space, technical flow, revision | Đúng cấu hình được duyệt chưa? | Source có đủ dòng tại cut-off chưa |
| Run | Run ID, start/end hoặc trạng thái dài hạn | Tác vụ nào đang/đã hoạt động? | Mọi dòng đều đúng nghiệp vụ |
| Replication object | Source/target technical object | Object nào đã initial/delta, object nào có lỗi? | Phạm vi persona đã an toàn |
| Messages/logs | Run, object, thời gian UTC | Lỗi kết nối, kiểu, khóa hoặc tài nguyên ở đâu? | Không có sai khác dữ liệu âm thầm |
| Metrics | Cửa sổ đo và ngữ nghĩa bộ đếm | Khối lượng xử lý được báo ra sao? | Đây là số dòng target hiện tại |
| Data evidence | Snapshot/cut-off và khóa | Đúng tập, đúng nội dung, đúng currency? | Quyền truy cập của người khác |
| Consumer evidence | Persona, model, policy, cùng cut-off | A100/AB thấy đúng phần được duyệt? | Source capture runtime không có backlog |

Với On Delta Interval, một trạng thái Active có thể phù hợp cho flow còn tiếp nhận thay đổi; không cần đợi nó Completed như một batch hữu hạn. Ngược lại, Active cũng không đủ để kết luận S2 đã tới đích. Phải đọc object/cửa sổ xử lý và đối chiếu r02/r03/r18.

Không lấy số sự kiện đã xử lý làm số dòng cuối: ở ca delta có 3 sự kiện, nhưng target cuối vẫn 15 dòng. Không lấy “không báo lỗi” làm bằng chứng đã đúng source. Khi thiếu metrics hoặc metrics chưa có, ghi thiếu bằng chứng; dùng truy vấn/ảnh chụp dữ liệu chỉ đọc đã được phép ở môi trường thật, không tự tạo log thay thế.

### Hồ sơ mô phỏng một tình huống cần bác bỏ

```text
Evidence card SIM-DELTA-01 — dữ kiện giả định, không phải SAP log
Plan: RF-LAB-AB-01
Source revision expected: S2
Run label provided: SIMULATED_RUN_A
Flow label: Active
Object: SRC_TXN_AB_V1 -> RAW_TXN_AB_V1
Target observed in fixture: still S1
Count: 15
USD amount/cost: 688.00 / 439.00
EUR amount/cost: 300.00 / 210.00
r02: 80.00 / 50.00
r03: present
r18: absent
Verdict: FAIL_DATA_CONTENT; freshness not proven
```

Phát biểu đúng là: “Tổng và số dòng không đổi nhưng target chưa khớp S2.” Không phát biểu “flow lỗi chắc do mạng” khi bằng chứng chưa xác định nguyên nhân. Sai dữ liệu có thể xuất phát từ chọn sai object, mốc tham chiếu lệch hoặc phần delta chưa tới; chẩn đoán cần thêm evidence chứ không sửa expected.

## 10. Khi có sự cố: bảo toàn bằng chứng trước khi retry

### 10.1. Đường xử lý ở mức quyết định

| Dấu hiệu | Việc kiểm chỉ đọc được ưu tiên | Không làm để chữa nhanh |
|---|---|---|
| Không tìm thấy source AB | Space, quyền đọc, object/revision đã duyệt | Chọn ALL hoặc xin toàn quyền chung |
| Deploy không qua | Thông báo, mapping, key, target name, điều kiện source/target | Chạy thử bằng tài khoản người khác |
| Initial thiếu r04 | Tập khóa, filter, mapping và cách preview | Loại r04 khỏi expected vì tiền bằng 0 |
| Có C300 | Source technical object, manifest phạm vi | Chỉ ẩn trên biểu đồ rồi nghiệm thu raw |
| r02 có hai phiên bản | Full key, cách đọc target, đường ghi bổ sung | DISTINCT bỏ dòng tùy tiện |
| Tổng khớp nhưng r03 còn | Đúng cut-off, object delta và trạng thái delete | Tuyên bố “sai số chấp nhận được” |
| Thay đổi đến chậm | Object log, backlog, thời gian xử lý, tải và interval | Hạ interval/tăng thread lên tối đa ngay |
| Cột mới hoặc kiểu thay đổi | Chênh metadata và khả năng hỗ trợ chính xác | Sửa target đang chạy hoặc bỏ cột tiền |

Không biến việc thu log thành chia sẻ dữ liệu nhạy cảm: run details có thể chứa tên hệ thống, object hoặc giá trị. Chỉ lưu/chia sẻ đúng phần cần thiết cho người có quyền; không dán mật khẩu, token, chuỗi kết nối hay bản xuất chứng từ thật vào tài liệu học.

### 10.2. Pause, resume và cleanup không đồng nghĩa

SAP mô tả pause làm dừng sao chép trong Datasphere nhưng tracking thay đổi ở nguồn có thể tiếp tục; pause lâu có thể tăng dữ liệu log chờ. Stop/cleanup có ảnh hưởng trạng thái và cách chạy lại khác theo load/run mode. Vì vậy không dùng một lệnh “stop rồi chạy lại từ đầu” cho mọi sự cố. Xem [Working With Existing Replication Flow Runs](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/working-with-existing-replication-flow-runs-da62e1e.md).

Trong bài không thực hiện các hành động này. Trong hệ thống thật, trước hành động có thay đổi trạng thái phải xác định người có thẩm quyền, run/object bị ảnh hưởng, target hiện tại, tác động đến consumer và phương án giữ bằng chứng. Nếu chưa rõ giữ hay xóa capture state thì dừng quyết định thay vì đoán.

Sau một lần retry được phép, tiêu chí chấp nhận vẫn là cùng nguồn/cut-off, đúng keys/payload và không thêm bản sao. Việc nút Resume không còn báo lỗi không thay thế việc kiểm. Nếu cần reinitialization, coi đó là thay đổi có phạm vi riêng với kế hoạch dữ liệu và người duyệt, không tự truncate target để thử.

### 10.3. Không dùng tính năng schema change như bảo hiểm chung

Nếu source hợp đồng đổi cột, phải rà lại mapping manifest và các phép kiểm. Không giả định một toggle tự xử lý mọi thêm/xóa/đổi kiểu, mọi connector hay mọi đích. SAP giới hạn tính năng thay đổi schema theo tổ hợp cụ thể, được mô tả ở [Modify Replication Flow Object Schemas and Settings](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Acquiring-and-Preparing-Data-in-the-Data-Builder/modify-replication-flow-object-schemas-and-settings-a24c71f.md). Ca local-table này không bật tính năng SLT hoặc tự sửa schema runtime.

## Sản phẩm mẫu: hồ sơ quyết định S1 → S2 hoàn chỉnh

### Bối cảnh, đầu vào và đường đi đến kết luận

Người rà nhận hợp đồng nạp A100/B200 vào standard space, 17 dòng danh mục S1 ở phần 2, ba thay đổi E01–E03 ở phần 7 và evidence card SIM-DELTA-01. Sản phẩm cần bàn giao không phải ảnh một flow màu xanh mà là **bản thiết kế kèm quyết định có thể tái kiểm**. Ca này chỉ dùng dữ liệu tổng hợp đã định nghĩa trong bài, không dùng dữ liệu tenant thật hoặc tình huống bên ngoài.

Trình tự đầu-cuối là: chọn đúng 15 dòng AB từ danh mục S1 → chốt manifest RF-LAB-AB-01 và mapping ở phần 4–5 → đối soát baseline theo bảy thành phần khóa → áp ba thay đổi synthetic → so target với đặc tả S2 độc lập bằng oracle phần 8 → ghi kết luận cho từng candidate và giữ kết quả SAP runtime ở trạng thái chưa thực hiện. Toàn bộ mã để tái kiểm đã nằm trong một khối JavaScript tự chứa; người học không phải điền hàm trống hoặc tải dataset khác.

### Vì sao chọn thiết kế này?

| Quyết định | Lý do và phương án bị loại | Bằng chứng kiểm lại |
|---|---|---|
| Object AB riêng, không dùng ALL rồi giấu C300 ở báo cáo | Phạm vi xử lý raw phải đúng hợp đồng từ đầu; filter dashboard không hợp thức hóa dữ liệu ngoài quyền | AB 15 khóa, ALL 17 khóa; wrongScope có extra=2 và forbidden=2 dù tiền bằng nhau |
| Khóa bảy thành phần, tiền không thuộc khóa | Bảo toàn danh tính giữa source/client/ledger/company/năm/chứng từ/item; thêm tiền sẽ biến cập nhật thành danh tính mới | r01/r07/r10–r13 phân biệt được; r02 chỉ có một phiên bản cuối |
| Initial and Delta, bảng đích riêng mới | Đích cần cả baseline và thay đổi; Delta Only không dựng đủ S1, dùng bảng người khác làm tăng rủi ro ghi đè | Manifest ghi tiền điều kiện Delta Capture chưa quan sát và không có phê duyệt xóa |
| Kiểm payload theo khóa trước khi chấp nhận tổng | E01–E03 cố ý có hiệu ứng ròng bằng 0; count và tổng không đo được freshness ở ca này | Target đứng yên S1 bị bác bỏ bằng missing=1, extra=1, changed=1 |

### Phiếu đầu ra của ca mẫu

Phiếu dưới là phần quyết định bổ sung cho manifest và runtime_evidence phần 5. Mã nhãn r02/r03/r18 tham chiếu đúng hai bảng S1 và định nghĩa r18 trong bài, **không thêm cột nhãn vào mapping**. Các verdict là expected của ca synthetic; trường runtime không được suy ra từ chúng.

```yaml
acceptance_record:
  record_id: SIM-REVIEW-AB-01
  plan_id: RF-LAB-AB-01
  evidence_family: SYNTHETIC_FIXTURE_ONLY
  flow: RF_TXN_AB_RAW_V1
  source: SRC_TXN_AB_V1
  target: RAW_TXN_AB_V1
  mapping: IDENTITY_12_COLUMNS
  key_contract: SEVEN_COMPONENT_K_FROM_SECTION_2
  reference_initial_snapshot: S1_AB_ROWS_R01_TO_R15
  reference_final_snapshot: S2_REMOVE_R03_REVISE_R02_ADD_R18
  expected_final_rows: 15
  expected_final_distinct_keys: 15
  decisive_final_state:
    r02: ONE_ROW_AMOUNT_100_00_COST_60_00
    r03: ABSENT
    r18: PRESENT_AMOUNT_MINUS_40_00_COST_MINUS_22_00
  expected_candidate_verdicts:
    initial_identity_copy: PASS_SYNTHETIC
    delta_final_state: PASS_SYNTHETIC
    unchanged_S1_against_S2: FAIL_DATA_CONTENT
    append_S1_and_S2: FAIL_DUPLICATE_AND_EXTRA
    source_ALL_against_AB: FAIL_SCOPE
    replay_same_fixture_batch: PASS_SYNTHETIC
  observed_source_cutoff_utc: NOT_OBSERVED
  observed_target_time_utc: NOT_OBSERVED
  sap_deployment: NOT_EXECUTED
  sap_run_id: NOT_EXECUTED
  sap_acceptance: NOT_EVALUATED_ON_SAP
```

Đây là tên trường và mã quyết định **tự định nghĩa của bài**, không phải định dạng import/export hoặc trạng thái sản phẩm SAP. Snapshot S2 là tập 15 dòng cụ thể, không phải chỉ cặp tổng 688.00/439.00; định nghĩa ba thay đổi và 12 cột cho phép tái dựng chính xác từng dòng.

| Tiêu chí Given–When–Then | Quyết định dự kiến và lý do |
|---|---|
| Given đúng hợp đồng AB và S1, When so bản chép đủ 12 cột, Then không có duplicate/missing/extra/changed/forbidden | PASS synthetic cho baseline; không suy là SAP đã nạp |
| Given S2 tham chiếu, When target chứa r02 mới, không r03, có r18 và mọi dòng khác nguyên vẹn, Then mọi bộ đếm sai khác bằng 0 | PASS synthetic cho delta vì đúng danh tính lẫn payload |
| Given S2 tham chiếu, When evidence card vẫn là S1 dù count/tổng khớp, Then lưu ba sai khác trước khi tìm nguyên nhân | FAIL_DATA_CONTENT; chưa đủ bằng chứng kết tội connector hoặc mạng |
| Given tên target đã có 500 dòng chưa rõ chủ, When rà thiết kế, Then dừng trước deploy/run và xác minh sở hữu | HOLD_TARGET_OWNERSHIP; không bật xóa để tạo một baseline đẹp |

Nhánh ngoại lệ cuối ngăn một quyết định đúng về dữ liệu trở thành hành động ghi trái phép. Một nhánh biên khác là r04 có AMOUNT/COST bằng 0: vẫn phải giữ khóa r04 trong baseline và S2; bỏ nó làm raw chỉ còn 14 dòng và thiếu một khóa dù tổng không đổi.

## Lỗi thường gặp và cách sửa

Bảng sau dùng để rà thiết kế hoặc dữ kiện đọc được; cột “Cách sửa” không cấp quyền thay đổi tenant. Mọi hành động ghi thật vẫn cần phạm vi và người phê duyệt tương ứng.

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Chọn ALL vì business name giống AB | Nhầm nhãn với technical identity; nạp thêm r16/r17 C300 dù tổng tiền không tăng | Sai: kiểm nhãn và tiền. Đúng: đối chiếu source technical object với manifest; so tập khóa, yêu cầu extra=0 và forbidden=0 |
| Dùng DOCUMENT/ITEM hoặc thêm AMOUNT vào khóa | Thiếu thành phần grain gây đè dòng hợp lệ; tiền trong khóa làm r02 đổi giá trị thành dòng mới | Dùng đúng bảy cột K; kiểm 15 khóa riêng và cặp khác client/ledger/source trước khi dùng Map |
| Dùng Delta Only cho đích rỗng cần snapshot | Bỏ qua bản ghi chưa đổi từ trước run; bảng có thể thiếu baseline dù delta vẫn hoạt động | Ghi yêu cầu baseline, chọn thiết kế Initial and Delta khi hai đầu và Delta Capture hỗ trợ; không suy khả năng chỉ từ tên object |
| Chấp nhận S2 bằng count=15 và tổng theo currency | Ba thay đổi có hiệu ứng ròng bằng 0; bản cũ S1 bị nhận nhầm là mới | So thiếu/thừa khóa và từng payload tại cùng cut-off; kiểm cụ thể r02/r03/r18, không thay expected theo target |
| Cộng USD/EUR hoặc đổi mọi tiền âm thành dương | Mất đơn vị hoặc mất dấu nghiệp vụ; tổng sai nhưng vẫn có vẻ hợp lý | Group theo currency, giữ scale 2 và dấu; r03 là dòng âm hợp lệ, E02 mới là delete kỹ thuật |
| Retry bằng cách nối thêm S2 vào S1 | Nhầm bảng trạng thái hiện tại với event log; tạo 30 dòng, 14 khóa bị lặp và giữ r03 đã xóa | Bác bỏ candidate append; thiết kế đối soát trạng thái cuối theo full key, lưu evidence trước mọi quyết định retry thật |
| Copy PASS oracle, manifest hoặc Active vào cột nghiệm thu SAP | Trộn bằng chứng thiết kế, thuật toán và runtime; tạo tuyên bố triển khai không có căn cứ | Tách ba tầng hồ sơ; deployment/run ghi NOT_EXECUTED, quan sát thời gian ghi NOT_OBSERVED, acceptance SAP chưa đánh giá |

## Bài thực hành

### Bài 1. Chọn object và đặt ranh giới

Có hai dòng trong catalog mô phỏng: `SRC_TXN_AB_V1` và `SRC_TXN_ALL_V1`, cùng business name “Giao dịch mẫu”. Người yêu cầu chỉ duyệt A100/B200; báo cáo chỉ đọc POSTED kỳ 12. Hãy ghi source, target, số object, ingestion scope và các filter **không** đặt trong ca chính. Nêu lý do không chọn ALL dù tổng USD không đổi.

### Bài 2. Tìm khóa bị thiếu thành phần

Một bản thiết kế dùng `(DOCUMENT, ITEM)`; bản thứ hai dùng `(COMPANY, FISC_YEAR, DOCUMENT, ITEM)`. Chỉ ra tối thiểu hai cặp dòng S1 chứng minh mỗi bản không đủ. Giải thích vì sao thêm AMOUNT vào khóa không phải cách sửa update.

### Bài 3. Đối soát số tiền và đơn vị

Không nhìn bảng kết quả, tính A100/USD và AB/USD của lát cắt báo cáo ở S1; nêu các nhãn được chọn. Sau đó tính raw AB/USD và nêu phần chênh lệch không thuộc báo cáo. Có thể viết một tổng 988.00 mà không có currency không?

### Bài 4. Nghiệm thu delta có tổng bằng nhau

Run card mô phỏng cho biết target có 15 dòng, USD 688.00/439.00 và EUR 300.00/210.00, flow Active. Nhưng r02 còn 80.00/50.00, r03 còn tồn tại, r18 chưa có. Kết luận PASS/FAIL, nêu ba sai khác và chỉ ra bằng chứng còn thiếu trước khi quy lỗi cho runtime.

### Bài 5. Review ý tưởng retry

Một người đề nghị append snapshot S2 vào target S1 “để không bỏ sót gì”. Tính số dòng, số khóa khác nhau và số khóa trùng của kết quả; nêu xử lý đúng với r02, r03 và r18 theo hợp đồng trạng thái hiện tại. Có thể suy từ oracle retry PASS rằng SAP đã đảm bảo exactly-once không?

### Bài 6. Tách kế hoạch với kết quả đã quan sát

Hãy hoàn thiện một evidence card chưa chạy thật: deployment_result, run_id, source_cutoff_utc, target_observed_utc và business_acceptance phải ghi gì? Mục nào được phép ghi là quyết định thiết kế đã duyệt? Nếu target name đã tồn tại và có 500 dòng chưa rõ chủ sở hữu, bước tiếp theo là gì?

### Bài 7. Quyền xem và quyền nạp

Persona A100 cần báo cáo kỳ 12, còn raw AB có cả client/ledger/năm khác. Một người kiểm dùng tài khoản kỹ thuật preview raw 15 dòng rồi khẳng định persona A100 an toàn vì dashboard có filter company. Hãy bác bỏ kết luận và mô tả bằng chứng cần có. Không đề xuất thay đổi quyền thật trong bài.

### Đáp án gợi ý cho bài thực hành

<details>
<summary>Mở đáp án 1–7 và cách lập luận</summary>

### Đáp án 1

Chọn source `SRC_TXN_AB_V1`, một object; target riêng `RAW_TXN_AB_V1`, không Map to Existing. Ingestion là toàn bộ 15 dòng của nguồn AB phiên bản S1, không đặt filter POSTED, kỳ 12, client 100 hoặc ledger 0L trong ca chính. Các filter đó thuộc lát cắt tiêu thụ đã định nghĩa. ALL vi phạm phạm vi vì chứa r16/r17 C300; hai dòng bù trừ nên AMOUNT/COST không đổi nhưng tập khóa và quyền xử lý sai.

### Đáp án 2

Với `(DOCUMENT, ITEM)`, r01/r07 đụng nhau dù khác company; r01/r10 đụng nhau dù khác năm. Các cặp r01/r11, r01/r12 và r01/r13 cũng chứng minh thiếu client, source và ledger. Bản thứ hai vẫn không phân biệt r01 với r11, r12 hoặc r13. Khóa đầy đủ là bảy thành phần đã chốt. AMOUNT là thuộc tính thay đổi: thêm nó vào khóa khiến update r02 có thể trở thành dòng mới thay vì thay thế đúng danh tính.

### Đáp án 3

A100/USD chọn r01/r02/r03/r04: 4 dòng, 180.00/118.00, contribution 62.00. AB/USD thêm r07/r08/r09: 7 dòng, 370.00/242.00, contribution 128.00. Raw USD có 13 dòng: 688.00/439.00. Phần chênh ngoài lát cắt gồm r05/r06/r10/r11/r12/r13: AMOUNT 318.00, COST 197.00. EUR giữ riêng: raw và báo cáo AB cùng 2 dòng, 300.00/210.00. Không diễn giải 988.00 là một tổng tiền thống nhất khi chưa có chính sách quy đổi và đơn vị.

### Đáp án 4

FAIL_DATA_CONTENT. So với S2: thiếu r18, thừa r03, cùng khóa r02 có AMOUNT/COST cũ. Count và tổng đều trùng là chủ ý của fixture. Active không xác nhận snapshot đã mới. Cần run/object identity, revision, cut-off nguồn, thời điểm đọc target, log/tiến độ delta và điều kiện bắt sự kiện. Không đủ bằng chứng để chỉ đích danh mạng, connector hay quyền là nguyên nhân.

### Đáp án 5

S1 nối S2 có 30 dòng, 16 khóa khác nhau, 14 khóa xuất hiện hai lần. Phải có r02 phiên bản mới duy nhất, r03 không còn và r18 có mặt; target cuối là 15 dòng. Oracle dùng final-state upsert/delete synthetic để kiểm hội tụ. Nó không thực hiện SAP runtime, không đo checkpoint và không chứng nhận delivery semantics. Nghiệm thu sau retry thật phải dựa vào dữ liệu và evidence của lần chạy cụ thể.

### Đáp án 6

Deployment và run ghi NOT_EXECUTED; thời điểm quan sát ghi NOT_OBSERVED; business acceptance trên SAP là NOT_EVALUATED_ON_SAP. Có thể ghi source/target/mapping/load type ở trạng thái DESIGN_ACCEPTED khi đã rà quyết định đó. Với target tồn tại 500 dòng chưa rõ chủ, dừng trước thay đổi, xác minh sở hữu/phụ thuộc và chọn lại đích riêng hoặc xin phê duyệt kế hoạch dùng đích hiện hữu. Không tự bật Delete All Before Loading, xóa bảng hay sửa tổng kỳ vọng.

### Đáp án 7

Preview raw bằng tài khoản kỹ thuật chỉ chứng minh tài khoản đó đọc được raw, không chứng minh persona A100 bị chặn B200 hoặc các client/ledger khác. Filter giao diện do người đọc thay đổi không phải bằng chứng policy. Cần danh tính persona, model/policy được duyệt, cùng cut-off và phép thử đọc được A100 đúng lát cắt nhưng không đọc được phần ngoài quyền qua các đường tiêu thụ được phép. Raw không được mặc nhiên cấp cho persona. Kết quả bài hiện tại vẫn là chưa kiểm chứng phân quyền SAP thật.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao “technical flow name khớp” vẫn chưa đủ để chứng minh đúng cấu hình đã deploy?
2. Delta Capture bật ở một local source table chứng minh điều gì, và chưa chứng minh điều gì về đích?
3. Một cột target không có trong source khác gì với cột nguồn bị bỏ sót khỏi hợp đồng mapping 12 cột?
4. Vì sao khoảng delta 10 phút không đồng nghĩa mọi thay đổi sẽ hiển thị trong vòng 10 phút?
5. Khi pause một flow có capture thay đổi, vì sao không nên diễn giải “pause là không phát sinh thêm tải hoặc dữ liệu chờ”?
6. Vì sao cần khóa/cut-off cùng với currency trong hồ sơ nghiệm thu, ngay cả khi không có chuyển đổi tỷ giá?

<details>
<summary>Mở đáp án câu hỏi tự kiểm tra 1–6</summary>

1. Tên không mã hóa revision đã deploy. Cùng flow name có thể đã thay source, mapping hoặc load setting; cần version/deployment evidence và source/target technical identity tương ứng, không chỉ ảnh tên flow.
2. Đó là một tiền điều kiện để local source hỗ trợ delta trong tổ hợp được SAP cho phép, không phải chứng cứ S2 đã tới đích. Vẫn phải rà khả năng hai đầu, run/object, cut-off và payload target; bài hiện chỉ giả định tiền điều kiện của lab.
3. Skip Unmapped Columns xử lý các cột đích bổ sung không có nguồn theo điều kiện sản phẩm, không cho phép âm thầm hạ hợp đồng 12 cột. Nếu bỏ một cột tiền hoặc khóa của source khỏi mapping, hợp đồng ca này đã sai; phải ghi sai khác và sửa thiết kế trước nghiệm thu, không dùng toggle để che.
4. Khoảng tiếp theo bắt đầu sau khi xử lý khoảng trước hoàn tất; thời gian xử lý, backlog và tải còn ảnh hưởng độ trễ. Mốc 10 phút là đề xuất nhịp chạy chứ không phải một SLA end-to-end đã đo.
5. Theo hành vi pause được SAP mô tả, nguồn vẫn có thể tiếp tục tracking thay đổi dù Datasphere chưa chép chúng tới target, nên logging/backlog có thể tăng. Cần theo dõi bằng chứng và kế hoạch vận hành được duyệt, không pause lâu rồi giả định không có hậu quả.
6. Currency giữ đúng đơn vị nhưng không định danh dòng hoặc thời điểm. r02 đổi payload và r03/r18 đổi tập khóa mà tổng từng currency vẫn bằng nhau; chỉ so cùng snapshot/cut-off và cùng full key mới phân biệt được bản cũ với trạng thái mong đợi.

</details>

## 11. Hồ sơ bàn giao có thể được người khác kiểm lại

Một bản thiết kế đủ để chuyển sang lab được phê duyệt cần gói tối thiểu:

- Technical identity của space, source, target và flow; source revision và phạm vi object đã duyệt.
- Mapping đủ 12 cột; khóa bảy thành phần; định dạng tiền, currency, dấu âm và số 0.
- Quyết định load type/run mode/interval, trạng thái tiền điều kiện Delta Capture và quyền, không chép giá trị mặc định chưa quan sát.
- Target strategy, xử lý xung đột tên, không có phê duyệt xóa dữ liệu thì không xóa.
- Fixture S1, định nghĩa S2 và ba sự kiện; expected theo keys/payload, count và currency.
- Mẫu evidence tách thiết kế/deploy/run/data; trạng thái chưa thực hiện được ghi trung thực.
- Danh sách rủi ro còn mở: cut-off runtime, nguồn capture, tài nguyên, quyền persona và khả năng vận hành.

Điều kiện kết thúc **bài mô phỏng** là mô tả đúng flow dự kiến và giải thích được tại sao oracle nhận S2 đúng nhưng bác bỏ stale, append và sai scope. Điều kiện này không đồng nghĩa được phép chạy production, không tự mở quyền, không publish báo cáo hay tạo lịch vận hành.

## Checklist nghiệm thu

Checklist này nghiệm thu **tài liệu thiết kế và oracle synthetic**, không thay checklist cấp phép chạy lab hoặc production. Với dữ kiện tenant chưa quan sát, điều kiện đạt là ghi trung thực trạng thái thiếu bằng chứng, không đánh dấu đã triển khai.

- [ ] Hợp đồng ghi đúng một source SRC_TXN_AB_V1, một target RAW_TXN_AB_V1 và flow RF_TXN_AB_RAW_V1 trong SP_TXN_LAB; không lẫn object ALL hoặc file space.
- [ ] Manifest có đủ 12 cột và bảy cột khóa K đúng grain; r01/r02 giữ hai item, r01/r11/r12/r13 không bị gộp.
- [ ] Tiền điều kiện local source đã deploy, có primary key và Delta Capture được nêu; khi chưa có tenant thì ghi REQUIRED_NOT_OBSERVED thay vì VERIFIED.
- [ ] Chiến lược target mới/riêng được chốt; trường hợp 500 dòng chưa rõ chủ phải HOLD, không có phê duyệt xóa thì không xóa.
- [ ] Initial synthetic có 15 dòng và 15 full keys, không có C300; USD 13 dòng với 688.00/439.00, EUR 2 dòng với 300.00/210.00.
- [ ] Lát cắt nghiệp vụ AB/USD chọn đúng 7 dòng, 370.00/242.00; EUR giữ riêng 2 dòng, 300.00/210.00; không lọc DRAFT/kỳ cũ khỏi raw.
- [ ] S2 có đúng một r02 100.00/60.00, không có r03, có r18 -40.00/-22.00; mọi payload khác giữ nguyên và r04 giá trị 0 vẫn tồn tại.
- [ ] Oracle nhận S2/replay với mọi bộ đếm sai khác bằng 0; bác S1 cũ bằng missing=1, extra=1, changed=1 dù count/tổng không đổi.
- [ ] Candidate append bị bác bằng duplicate=14, extra=1; candidate ALL bị bác bằng extra=2, forbidden=2, không sửa expected để cho qua.
- [ ] Bằng chứng quyết định liên kết plan/revision, source/target và snapshot tham chiếu; thời gian runtime chưa thấy để NOT_OBSERVED, deployment/run để NOT_EXECUTED.
- [ ] Load type/run mode/interval được phân biệt; đề xuất 10 phút không được báo là lịch đã tạo hoặc SLA, không tự tuning/thread hay thay schema thật.
- [ ] Hồ sơ nói rõ oracle không kiểm quyền persona hoặc exactly-once SAP; không dùng tài khoản kỹ thuật preview để chứng minh phân quyền, không chứa secrets hoặc log chứng từ thật.

## Tài liệu tham khảo

Các liên kết dưới đây hỗ trợ hành vi sản phẩm; fixture, manifest, verdict và số tiền trong bài là thiết kế học tập, không trích từ SAP. Cần đối chiếu tài liệu hiện hành với release/tenant thực tế; tài liệu public không chứng minh tenant cụ thể đã đủ điều kiện. Không giả định đã đọc được nội dung SAP Note yêu cầu đăng nhập chỉ vì trang public có dẫn số Note.

1. [Creating a Replication Flow](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Acquiring-and-Preparing-Data-in-the-Data-Builder/creating-a-replication-flow-25e2bd7.md): điểm vào thiết kế, quyền và vòng đời object.
2. [Add the Source for a Replication Flow](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Acquiring-and-Preparing-Data-in-the-Data-Builder/add-the-source-for-a-replication-flow-7496380.md): connection, container và source object.
3. [Add the Target for a Replication Flow](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Acquiring-and-Preparing-Data-in-the-Data-Builder/add-the-target-for-a-replication-flow-ab490fb.md): đích và cách xử lý unmapped target columns.
4. [SAP Datasphere Targets for Replication Flows](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Acquiring-and-Preparing-Data-in-the-Data-Builder/sap-datasphere-targets-for-replication-flows-12c45eb.md): local target và việc tạo bảng khi deploy.
5. [Select Source and Target Connections for Replication Flows](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Acquiring-and-Preparing-Data-in-the-Data-Builder/select-source-and-target-connections-for-replication-flows-1089119.md): điều kiện tổ hợp hai đầu và Delta Capture.
6. [Configure the Run Settings of a Replication Flow](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Acquiring-and-Preparing-Data-in-the-Data-Builder/configure-the-run-settings-of-a-replication-flow-3f5ba0c.md): load/run mode, interval và hành vi đích có sẵn.
7. [Monitoring Flows](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/monitoring-flows-b661ea0.md): flow/run details, trạng thái, logs và metrics.
8. [Working With Existing Replication Flow Runs](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/working-with-existing-replication-flow-runs-da62e1e.md): pause/resume/stop và ảnh hưởng đến state.
9. [Modify Replication Flow Object Schemas and Settings](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Acquiring-and-Preparing-Data-in-the-Data-Builder/modify-replication-flow-object-schemas-and-settings-a24c71f.md): điều kiện hỗ trợ khi schema thay đổi.
