# Chạy lại tác vụ lỗi và xác minh dữ liệu không bị nhân đôi

> **Trọng tâm bài học:** Xác định đúng phần cần phục hồi sau một tác vụ lỗi và chứng minh đích hội tụ về ảnh chứng từ đã chốt, thay vì chỉ nhìn trạng thái thành công hoặc tổng doanh thu.
> **Nguyên tắc cốt lõi:** Với cùng nguồn, cut, quy tắc và phạm vi, nhận lại dữ liệu phải giữ nguyên mỗi full key cùng payload đúng một lần; nghiệm thu đồng thời khóa, số dòng, tổng có dấu và bằng chứng từng lượt, rồi tách kết luận fixture khỏi quyền và runtime thật.

## Mục tiêu học tập

- Phân biệt lần chạy mới, retry tác vụ thất bại, thành công kỹ thuật và hoàn tất đối soát; chỉ ra vì sao L2 sai nghiệp vụ có thể không được retry phía sau sửa lại.
- Xác định ba khóa thiếu của DT-06, tính trạng thái T0/T2/T3p/T3 theo công ty và tổng dương, âm, ròng đúng đơn vị triệu VND.
- Thiết kế hợp đồng nhận lại cho ảnh nguồn bất biến: thêm khóa thiếu, giữ nguyên bản giao lại giống hệt và chặn xung đột cùng khóa khác payload.
- Kiểm chứng oracle tổng hợp bằng đối chiếu hai phía key/payload, multiplicity, ca mất dòng0, hai giao dịch cùng75 và replay không đổi trạng thái.
- Lập biên bản phục hồi có nguồn/cut/rule, lịch sử attempt, prefix liên tục và điều kiện HOLD khi thiếu readback hoặc nguồn không tái lập được.
- Tách nghiệm thu dữ liệu khỏi nghiệm thu audience U-A/U-B/U-AB/U-0, bằng chứng runtime và điều kiện công bố; không suy quyền từ một số tổng đúng.

Một tác vụ nạp báo lỗi không cho biết chắc đích chưa thay đổi. Ngược lại, một tác vụ báo thành công không chứng minh đã lấy đủ dữ liệu cần cho báo cáo. Khi chạy lại, người phụ trách phải trả lời đồng thời hai câu hỏi: **cần thực hiện lại phần việc nào** và **trạng thái dữ liệu cuối phải là gì**.

Bài này thuộc chương **Quyền và tác vụ Datasphere** của **SAP_DATA_ANALYTICS**. Mục đích là theo vết từ chứng từ nguồn, quy tắc lọc và từng lượt nạp tới bảng đích, rồi kiểm chứng việc phục hồi bằng khóa, nội dung dòng và các tổng có dấu. Đây là một phần của công việc xây dựng, kiểm chứng báo cáo, kế hoạch và sản phẩm dữ liệu từ chứng từ SAP; không phải hướng dẫn bấm chạy lại mọi loại flow hoặc thiết lập một cơ chế phục hồi phổ quát.

**Giới hạn thực hành:** Mọi chứng từ, manifest, mã run, checkpoint và persona dưới đây là dữ liệu tổng hợp. JavaScript chỉ xử lý mảng trong bộ nhớ, không gọi API, không mở connection, không ghi cơ sở dữ liệu, không đổi quyền hoặc lịch, không chạy tác vụ và không triển khai SAP. Những hành động vận hành được trình bày như nội dung của một phương án cần người có thẩm quyền duyệt. Kết quả oracle không phải bằng chứng đã thực hiện trên tenant.

## 1. Phục hồi đúng là hội tụ về một trạng thái đã chốt

### 1.1 Không dùng số lần chạy làm danh tính giao dịch

Một dòng chứng từ có thể được đọc lần đầu, được gửi lại sau timeout và xuất hiện lần nữa trong một lần phục hồi. Ba lần quan sát đó không nhất thiết là ba giao dịch. Nếu thêm `attempt_id` vào khóa của bảng current rồi cộng cả ba dòng, báo cáo sẽ nhân số tiền trong khi cơ chế ghi vẫn có vẻ hoạt động bình thường.

Ngược lại, hai chứng từ khác số có cùng công ty, ngày và số tiền có thể đều hợp lệ. Khử trùng theo amount, theo tham chiếu hóa đơn hoặc bằng `DISTINCT` trên các cột trình bày có thể làm mất một giao dịch thật. Quy tắc chống nhân đôi phải bắt đầu từ **grain và khóa được nguồn bảo đảm**, không bắt đầu từ một phép cộng tiện tay.

Trong bài, sản phẩm đích là ảnh chi tiết hiện hành của một tập chứng từ tại mốc đã chốt, mỗi khóa nguồn xuất hiện đúng một lần. Đây không phải bảng nhật ký append của mọi lần giao nhận. Nếu tổ chức cần nhật ký lần giao, giữ ở grain khác và không cộng nhật ký ấy như số liệu current.

### 1.2 Tách bốn kết luận

| Cổng | Câu hỏi phải trả lời | Không được thay bằng |
|---|---|---|
| Phạm vi phục hồi | Đúng object, lượt, ảnh nguồn, quy tắc và phạm vi được duyệt chưa? | Tên file hay nhãn “retry” chung chung |
| Thực thi | Tác vụ nào đã chạy, còn hoạt động hoặc chưa rõ kết quả? | Chỉ một trạng thái tổng của chain |
| Dữ liệu | Đích đủ khóa, không lặp, đúng payload và tổng theo company chưa? | Count hoặc grand total riêng lẻ |
| Phát hành | Consumer đúng audience đã đọc được ảnh được nghiệm thu chưa? | Oracle cục bộ hoặc thành công của tài khoản quản trị |

Một cổng đạt không tự cấp bằng chứng cho cổng khác. Có thể kết luận “fixture phục hồi đúng” đồng thời giữ “SAP runtime chưa kiểm” và “chưa được phát hành”. Cách viết này hữu ích hơn một chữ PASS không nêu phạm vi.

### 1.3 Định nghĩa chạy lặp ổn định của bài

Với cùng baseline `B`, tập đầu vào `I`, quy tắc `R` và phạm vi `P`, gọi phép nhận trong mô hình là `F`. Yêu cầu thử lại là `F(F(B,I,R,P),I,R,P)` có cùng **trạng thái nghiệp vụ** với `F(B,I,R,P)`.

Đẳng thức đó chưa chứng minh lần chạy đầu đúng. Một quy tắc luôn bỏ dòng âm có thể lặp ổn định nhưng vẫn sai. Vì vậy phải kiểm thêm kết quả với expected độc lập. Cũng không mở rộng đẳng thức sang một nguồn đã đổi, một ảnh snapshot khác hoặc payload cùng khóa bị xung đột.

### 1.4 Luồng quyết định phục hồi trong mô hình

Sơ đồ mô tả việc lập và kiểm một candidate tổng hợp. Các nút ngoài fixture chỉ ghi nhu cầu bằng chứng, không kích hoạt hành động SAP; thiếu bằng chứng không được đi vòng qua cổng HOLD.

```mermaid
flowchart TD
  A["Ghi nhận lỗi và giữ lịch sử attempt"] --> B["Chốt manifest, cut, rule và phạm vi"]
  B --> C{"Trạng thái đích và writer đã rõ?"}
  C -->|"Chưa"| H["HOLD hoặc UNKNOWN; giao owner làm rõ"]
  C -->|"Rõ trong fixture"| D["Đối chiếu full key và payload hai phía"]
  D --> E{"Có khóa lặp hoặc payload xung đột?"}
  E -->|"Có"| H
  E -->|"Không"| F["Tạo candidate nhận lại phần thiếu và phần giao"]
  F --> G["Kiểm dòng, company, dương, âm và replay"]
  G --> I{"Dữ liệu và prefix L1-L3 cùng context đạt?"}
  I -->|"Không"| H
  I -->|"Đạt"| J["PASS riêng fixture; giữ nguyên bằng chứng"]
  J --> K["Runtime và consumer vẫn HOLD đến khi có chứng cứ được phép"]
```

## 2. Hiểu đúng hành động trước khi chọn chạy lại

### 2.1 Các nhãn giao diện không có cùng tác động

Theo tài liệu **Monitoring Task Chains**, `Start Run` tạo một lần chạy mới; chức năng retry của lần chạy thất bại tiếp tục từ tác vụ con thất bại và bỏ qua phần đã thành công, kể cả trong chain lồng. Retry giữ log ID của chain, nhưng tạo log ID mới cho tác vụ con thử lại; thực thi thay mặt người dùng gốc. Đây là mô tả sản phẩm, không phải bảo đảm rằng dữ liệu của từng task đã đúng. [SAP: Monitoring Task Chains](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/monitoring-task-chains-4142201.md)

Trong một phương án phục hồi, ghi đúng nhãn hành động và phiên bản tài liệu tương ứng. Không gọi mọi thao tác là “restart từ đầu”, cũng không gọi mọi lần chạy mới là “tiếp tục checkpoint”. Những câu hỏi quyết định gồm:

- Đang chọn lần chạy nào của chain, có đúng lần cuối và trạng thái đủ điều kiện không?
- Tác vụ con nào được hệ thống chọn để thử lại, và phần nào sẽ bị bỏ qua?
- Những bước đã thành công có thật sự tạo output đáp ứng hợp đồng hiện tại không?
- Sau lần chạy lỗi có lượt theo lịch hoặc người khác ghi vào cùng đích không?
- Người thực hiện, ngữ cảnh chạy và phạm vi dữ liệu có còn là ngữ cảnh đã duyệt không?

**Suy luận cho thiết kế của bài:** Nếu lỗi nghiệp vụ nằm trong một bước đã được đánh dấu thành công, chỉ retry bước thất bại phía sau chưa chắc đọc lại phần sai đó. Phải có kế hoạch riêng xác định phần cần tái lập và cách kiểm kết quả; không tự sửa trạng thái của task để ép engine chọn lại đường chạy.

### 2.2 Auto-retry, task ports và cổng dữ liệu

SAP cho phép cấu hình auto-retry cho các task được hỗ trợ, đồng thời có task ports, nhánh song song và lựa chọn bỏ qua lỗi ảnh hưởng tới cách chain tiếp tục hoặc đánh giá trạng thái. Cần xem cấu hình có hiệu lực của đúng task, không suy từ mặc định hay biểu tượng xanh. [SAP: Creating a Task Chain](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/d1afbc2b9ee84d44a00b0b777ac243e1.html?locale=en-US&version=cloud)

Trong lab, “đủ L1, L2, L3” là một **cổng đối soát do bài thiết kế**, không phải tên một task kiểm chất lượng sẵn có của SAP. Dù đường thực thi cho phép tiếp tục, cổng phát hành vẫn phải giữ lại nếu một lượt chưa có bằng chứng đủ dữ liệu. Không đổi cấu hình bỏ qua lỗi chỉ để chain đổi màu.

### 2.3 Save không đồng nghĩa phiên bản đang phục vụ

SAP phân biệt định nghĩa design-time đã lưu và bản runtime được triển khai. Vì thế sửa điều kiện lọc trong editor không tự chứng minh lần phục hồi đã dùng quy tắc mới. [SAP: Saving and Deploying Objects](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/saving-and-deploying-objects-7c0b560.md)

Hồ sơ của bài dùng nhãn `R1_BAD_NEGATIVE_FILTER` và `R2_KEEP_SIGNED` để diễn đạt hai quy tắc tổng hợp. Chúng không phải version ID của SAP. Muốn áp dụng ngoài lab, cần bằng chứng nối được cấu hình được duyệt → bản runtime tương ứng → lần thực thi → output được đọc lại. Nếu thiếu một mắt xích, ghi UNKNOWN thay vì tự điền một số version.

### 2.4 Tác động ghi phải được xác minh trước

Với transformation flow, tài liệu target phân biệt lựa chọn xóa toàn bộ nội dung trước nạp với việc thêm/cập nhật dữ liệu, trong đó cập nhật theo UPSERT phụ thuộc primary key. Bộ lọc nguồn không tự biến thao tác xóa toàn bảng thành thay một lát nghiệp vụ. [SAP: Create or Add a Target Table to a Transformation Flow](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/create-or-add-a-target-table-to-a-transformation-flow-0950746.md)

Bài không hướng dẫn xóa đích để “làm sạch cho dễ chạy”. Trước mọi đề xuất ghi, cần biết bảng chứa phạm vi nào, các writer và consumer nào đang dùng nó, dữ liệu ngoài phạm vi nào phải bất biến, có thể phục hồi thế nào và ai được phép chấp thuận. Nếu chưa biết, chưa có phương án chạy lại đủ điều kiện.

## 3. DT-06: tổng vẫn đúng trong khi từng công ty sai

### 3.1 Hợp đồng nguồn phải giữ nguyên

Tình huống **DT-06** có kỳ **06/2026**, sổ **0L**, múi giờ **Việt Nam UTC+07:00**, đơn vị **triệu VND**. Cả bốn dòng đã ghi sổ, cùng tiền VND, không thuế, không quy đổi tỷ giá. Dấu của bản đảo đã nằm trong amount. Chỉ tiêu là tổng giá trị có dấu theo ngày hạch toán; không loại hóa đơn gốc chỉ vì đã có dòng đảo.

Khóa dòng của tình huống gồm `system + company + fiscalYear + document + item`. Không rút về `document + item` mà bỏ namespace. `ledger=0L` là điều kiện phạm vi và một trường cần đối chiếu; bài không tự thêm ledger vào định nghĩa khóa đã cho.

| Nhãn lab | Hệ thống | Công ty | Năm | Chứng từ/dòng | Giờ ghi sổ 30/06 | Tham chiếu | Giá trị triệu VND | Lượt |
|---|---|---|---|---|---|---|---:|---|
| A1 | S1 | A | 2026 | 61001/10 | 16:20 | INV-A | 120 | L1 |
| A2 | S1 | A | 2026 | 61002/10 | 17:15 | Đảo INV-A | -120 | L2 |
| B1 | S1 | B | 2026 | 62001/10 | 17:40 | INV-B | 75 | L3 |
| B2 | S1 | B | 2026 | 62002/10 | 17:50 | INV-B2 | 45 | L3 |

Các khoảng của nhật ký thử là: L1 đến hết 17:00; L2 sau 17:00 đến hết 17:30; L3 sau 17:30 đến hết 18:00. Mốc đối chiếu là **18:00 ngày 30/06/2026 UTC+07:00**. Đây không phải mô tả cơ chế delta của một nguồn SAP cụ thể; khi triển khai phải dùng cơ chế theo dõi được nguồn hỗ trợ.

### 3.2 Hiện trạng không được viết lại thành lịch sử thành công

- L1 đã đưa A1 vào đích.
- L2 bị quy tắc lọc dấu âm làm mất A2. Một task hoàn tất kỹ thuật vẫn có thể tạo zero output theo quy tắc sai.
- L3 bị bỏ qua khi tác vụ dừng.
- Trước sửa, đích chỉ có A1. Không có bằng chứng rằng cả kỳ đã được nạp đủ.

| Phạm vi | Dòng nguồn | Giá trị nguồn | Giá trị đích trước sửa | Đích trừ nguồn | Sau nạp bù đúng |
|---|---:|---:|---:|---:|---:|
| A | 2 | 0 | 120 | 120 | 0 |
| B | 2 | 120 | 0 | -120 | 120 |
| Toàn bộ | 4 | 120 | 120 | 0 | 120 |

Grand total đích 120 đúng bằng grand total nguồn 120. Nhưng ở A, đích cao 120; ở B, đích thấp 120. Không được dùng số tổng đúng này làm điểm xuất phát để tuyên bố dữ liệu chỉ cần “chạy thêm cho chắc”. Trước hết phải định danh chính xác ba khóa thiếu và nguyên nhân của từng nhóm.

### 3.3 Ba trạng thái trung gian có expected riêng

| Ảnh lab | Các dòng có ở đích | Số dòng/khóa | A | B | Ròng | Kết luận dữ liệu tại mốc 18:00 |
|---|---|---|---:|---:|---:|---|
| T0 trước sửa | A1 | 1/1 | 120 | 0 | 120 | HOLD: thiếu A2, B1, B2 |
| T2 sau bù đúng L2 | A1, A2 | 2/2 | 0 | 0 | 0 | HOLD: còn thiếu B1, B2 |
| T3p giả lập L3 ghi được B1 rồi mất kết quả | A1, A2, B1 | 3/3 | 0 | 75 | 75 | HOLD: thiếu B2; vận hành còn phải xác minh |
| T3 sau bù đủ L2/L3 | A1, A2, B1, B2 | 4/4 | 0 | 120 | 120 | PASS chỉ cho dữ liệu fixture |

T3p là một **điểm tiêm lỗi giả định** để thử logic nhận lại. Bài chủ động đặt B1 đã có trong mảng; không suy từ một timeout thật rằng B1 đã commit. Trên hệ thống thật, nếu chưa đọc lại được trạng thái đích thì kết quả ghi vẫn UNKNOWN.

Sau T3: tổng dương là `120 + 75 + 45 = 240`, tổng âm `-120`, tổng ròng `120`. Có bốn khóa khác nhau. Hai dòng A không triệt tiêu danh tính của nhau khi số tiền bù trừ.

## 4. Lập phương án phục hồi có ranh giới

### 4.1 Phiếu trước hành động

Một phiếu đủ dùng không chỉ ghi “retry job”. Nó cần nêu phạm vi đọc, tác động ghi, phiên bản và điều kiện dừng. Ví dụ sau là **đặc tả tổng hợp trên giấy**, không phải một phiếu phê duyệt thật:

| Trường | Giá trị hoặc điều kiện của DT-06 |
|---|---|
| Sản phẩm | Chi tiết doanh thu hiện hành S1, A/B, năm 2026, kỳ 06, sổ 0L |
| Cut dữ liệu | Đến 18:00 ngày 30/06/2026 UTC+07, giữ ảnh nguồn DT06_C18 |
| Quy tắc dự kiến | R2_KEEP_SIGNED; không lọc riêng số âm, không loại riêng hóa đơn gốc |
| Expected đầy đủ | A1/A2/B1/B2; A=0, B=120, ròng=120 triệu VND |
| Phần cần bù | A2 của L2; B1/B2 của L3, sau khi kiểm trạng thái đích thực tế |
| Phần đã có | A1, chỉ được tái sử dụng khi khóa/payload và nguồn gốc phù hợp |
| Chính sách nhận lại lab | Cùng khóa/cùng payload: không thêm current; khác payload: giữ xung đột |
| Đích và phạm vi ngoài bài | Phải do owner xác nhận; lab không mô hình hóa bảng dùng chung |
| Writer/lịch giao nhau | Phải được điều phối; không giả rằng khóa một flow là khóa mọi writer |
| Cửa dừng | Nguồn/cut đổi; identity sai; xung đột payload; đọc lại thiếu; thao tác chưa rõ tác động |
| Phục hồi/phát hành | Người có thẩm quyền xác nhận kế hoạch; chưa có runtime/readback thì HOLD |

Sửa quy tắc cần một danh tính rule mới trong hồ sơ. Không đổi tên lần chạy cũ thành R2, không sửa count lịch sử của L2 từ 0 thành 1. Một output L1 cũ có thể được đối chiếu và tái sử dụng về mặt dữ liệu nếu chứng minh phù hợp; điều đó không khẳng định engine sẽ tự tái sử dụng hoặc tự chọn lại L1 theo cùng cách.

### 4.2 Quyết định theo trạng thái quan sát

| Quan sát đã có | Cách diễn giải | Quyết định trước bước tiếp theo |
|---|---|---|
| Task còn hoạt động hoặc đang auto-retry | Kết quả chưa kết thúc | Không phát thêm lượt tay chỉ để thử |
| Task thất bại, đích chưa đọc được | Có thể chưa ghi, ghi một phần hoặc đã ghi nhưng chưa có xác nhận | UNKNOWN; cần readback và owner điều phối |
| Task hoàn tất, L2 output rỗng do lọc số âm | Lỗi quy tắc nghiệp vụ, không nhất thiết là lỗi engine | Đề xuất sửa có kiểm soát và xác định lại phạm vi cần bù |
| L3 có B1 đúng, B2 thiếu | Phục hồi phải chịu được phần giao nhau B1 | Thử chính sách nhận lại trên fixture, kiểm hỗ trợ thật riêng |
| Cùng key B1 có amount khác | Chưa biết payload nào đúng tại cut | HOLD; không lấy bản đến sau làm chuẩn mặc định |
| Đích khớp bốn key nhưng chưa có log/cohort/runtime | Dữ liệu quan sát có thể đúng, nguồn gốc chưa đủ | PASS giới hạn nếu hợp đồng cho phép; giữ HOLD vận hành |

Không biến một bản sao lưu, một log hoặc một giá trị checkpoint chưa đọc được thành số 0. Không xóa bằng chứng lỗi để lần chạy sau có nhật ký “sạch”.

### 4.3 Tránh thao tác reset như một phép thử

Tài liệu **Watermarks** mô tả watermark của transformation flow delta và cho biết reset làm lần sau chuyển lại toàn bộ dữ liệu; reset còn xóa các record trong Data Remediation table. Do đó reset không phải một cách vô hại để “thử lại xem sao”. [SAP: Watermarks](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/watermarks-890897f.md)

Trong bài, `certifiedPrefix` chỉ là mốc đối soát **của lab**, không phải watermark SAP. Không lấy các khoảng L1/L2/L3 để viết đè watermark, không sửa bảng delta nội bộ và không tự tăng một mốc thời gian để bỏ qua phần khó xử lý.

### 4.4 Không lẫn “cùng flow” với “toàn đích không có cạnh tranh”

SAP không hỗ trợ chạy đồng thời hai lần của cùng một flow; monitor có thể trả tình trạng đã có run đang hoạt động. Điều này không đủ chứng minh mọi đường ghi khác tới cùng bảng đều đã được loại trừ. [SAP: Monitoring Flows](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/monitoring-flows-b661ea0.md)

**Suy luận áp dụng:** Kế hoạch phải xét lịch của chain, tác vụ chạy độc lập, writer khác và lượt phục hồi đang chờ kết quả. Nếu một writer khác đổi dữ liệu trong khoảng đọc–kiểm–ghi, expected từ ảnh cũ có thể không còn phù hợp. Lab dưới đây cố định toàn bộ đầu vào nên không kiểm chứng được khóa phân tán, transaction isolation hoặc phục hồi sau crash thật.

## 5. Những phép kiểm bắt được nhân đôi và mất dữ liệu

### 5.1 Đối chiếu khóa trước tổng tiền

Bộ kiểm của DT-06 cần ít nhất các đại lượng sau, trong cùng scope và ảnh nguồn:

1. Số dòng vật lý ở actual.
2. Số khóa khác nhau và số bản sao dư `rows - distinct keys`.
3. Tập khóa expected không có ở actual.
4. Tập khóa actual không có ở expected.
5. Payload khác trên khóa chỉ xuất hiện một lần ở cả hai phía.
6. Dòng ngoài phạm vi, khóa thiếu/null và kiểu amount không hợp lệ.
7. Số dòng và tổng có dấu theo công ty, cùng tổng dương/âm/ròng.

Nếu key actual bị lặp, không tùy ý chọn một payload để so rồi báo changed=0 như dữ liệu đã sạch. Trong oracle, `changed` chỉ được tính trên nhóm actual có đúng một dòng. Cổng duplicate đã đủ giữ HOLD cho nhóm còn lại.

### 5.2 Cùng key không đồng nghĩa được phép ghi đè

Ở cut DT06_C18, A2 có amount `-120`. Nếu nhận lại A2 với amount `+120`, có ít nhất ba khả năng về mặt điều tra: rule sai, nguồn thuộc ảnh khác hoặc payload bị thay. Không có dữ kiện nào cho phép chọn bản đến sau theo thời gian mạng rồi nâng mốc chứng nhận.

Chính sách lab chỉ chấp nhận:

- Key chưa có, payload hợp lệ đúng scope: thêm vào candidate current.
- Key đã có, payload giống hệt: ghi nhận giao lại, không thêm current.
- Key đã có, payload khác: ném lỗi xung đột, không trả candidate để chứng nhận.

Đây là một hợp đồng cho fixture bất biến, không phải thuật toán CDC cho update/delete thực tế. Nếu sản phẩm cần nhận thay đổi hợp lệ trên cùng key, phải có hợp đồng version/thứ tự và expected cho ảnh mới; không dùng hàm này như UPSERT phổ quát.

### 5.3 Một số trạng thái sai đáng thử

| Ca độc lập | Actual so với chuẩn T3 | Dòng/khóa | A | B | Ròng | Điều bắt lỗi |
|---|---|---|---:|---:|---:|---|
| A: chỉ T0 | Có A1 | 1/1 | 120 | 0 | 120 | Thiếu ba key dù tổng đúng |
| B: chỉ bù L2 | Có A1/A2 | 2/2 | 0 | 0 | 0 | Thiếu hai key B |
| C: L3 ghi B1 rồi retry bằng append | B1 xuất hiện hai lần, có B2 | 5/4 | 0 | 195 | 195 | Một bản sao dư và tiền B sai |
| D: nhận lại theo hợp đồng lab | Đủ A1/A2/B1/B2 | 4/4 | 0 | 120 | 120 | Không còn sai khác trong fixture |
| E: replay toàn ảnh bằng append | Mỗi dòng có hai bản | 8/4 | 0 | 240 | 240 | Bốn bản sao dư; A vẫn 0 không có nghĩa đúng |
| F: nhân đôi cả gốc lẫn đảo A | A1/A2 mỗi dòng hai bản | 6/4 | 0 | 120 | 120 | Hai bản sao dư dù mọi tổng company vẫn khớp |
| G: sửa bù amount | A1=130, B1=65 | 4/4 | 10 | 110 | 120 | Hai payload sai và tổng company sai |
| H: đổi key B2 | B2 thành chứng từ 62999, giữ amount45 | 4/4 | 0 | 120 | 120 | Thiếu một key, thừa một key |
| I: nhận cả ảnh đúng vào T0 bằng append | A1 có hai bản | 5/4 | 120 | 120 | 240 | Tái đọc baseline không mặc nhiên an toàn |

Ca F cũng minh họa nguy cơ join bản đảo với một danh mục tham chiếu không duy nhất. Nếu cả gốc và đảo cùng bị nhân, tiền A vẫn 0. Count, multiplicity và tập key mới cho thấy output không còn grain một dòng chứng từ.

### 5.4 Metric phục vụ điều tra, không thay expected

SAP phân biệt metric số record ghi trong một run với số active record trước/sau của target khi metric có sẵn. Hai loại số đếm trả lời hai câu hỏi khác nhau. [SAP: Metrics for Transformation Flows](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/metrics-for-transformation-flows-b42fa5b.md)

Trong T3p, incoming của lần retry có hai dòng B1/B2 nhưng candidate chỉ cần thêm B2; B1 là phần giao đã có. Không suy rằng “2 record trong metric” luôn tương ứng “2 giao dịch mới”, cũng không đoán metric thật phải bằng inserted count của hàm JavaScript. Hồ sơ cần giữ đơn vị, cấp đo, object/run và ngữ nghĩa của từng cột.

## 6. Oracle JavaScript: chỉ xử lý fixture trong bộ nhớ

Mã sau tự chứa. Expected được khai báo độc lập bằng bốn dòng chuẩn, không lấy actual làm chuẩn. Có thể đọc, tính trên giấy hoặc chạy như JavaScript trong một môi trường học tập; không cần package, tài khoản hay network. Mã không mô phỏng engine SAP, transaction log, độ bền hoặc cơ chế watermark.

```javascript
'use strict';
const clone = x => JSON.parse(JSON.stringify(x));
const assert = (ok, message) => { if (!ok) throw new Error(message); };
const same = (a,b) => JSON.stringify(a) === JSON.stringify(b);
const mustThrow = (fn, text) => {
  let message = '';
  try { fn(); } catch (e) { message = String(e.message); }
  assert(message.includes(text), 'EXPECTED_ERROR_' + text + ':' + message);
};
const row = (id,company,doc,time,reference,signed) => ({
  id, system:'S1', company, fiscalYear:'2026', document:doc, item:'10',
  ledger:'0L', postedAt:'2026-06-30T' + time + ':00+07:00',
  reference, signed, currency:'VND', unit:'MILLION_VND'
});
const source = [
  row('A1','A','61001','16:20','INV-A',120),
  row('A2','A','61002','17:15','Đảo INV-A',-120),
  row('B1','B','62001','17:40','INV-B',75),
  row('B2','B','62002','17:50','INV-B2',45)
];
// Expected is entered independently, not selected from source or target.
const expected = [
  row('E_A1','A','61001','16:20','INV-A',120),
  row('E_A2','A','61002','17:15','Đảo INV-A',-120),
  row('E_B1','B','62001','17:40','INV-B',75),
  row('E_B2','B','62002','17:50','INV-B2',45)
];
const keyFields = ['system','company','fiscalYear','document','item'];
const payloadFields = ['ledger','postedAt','reference','signed','currency','unit'];
const key = r => JSON.stringify(keyFields.map(f => r[f]));
const payload = r => JSON.stringify(payloadFields.map(f => r[f]));
const validateRow = r => {
  assert(r && typeof r === 'object', 'INVALID_ROW');
  for (const f of keyFields) {
    assert(typeof r[f] === 'string' && r[f].trim() !== '', 'INVALID_KEY_' + f);
  }
  assert(/^\d{4}$/.test(r.fiscalYear), 'INVALID_YEAR');
  assert(Number.isSafeInteger(r.signed), 'INVALID_AMOUNT');
  assert(r.currency === 'VND' && r.unit === 'MILLION_VND', 'INVALID_UNIT');
  assert(typeof r.ledger === 'string' && r.ledger !== '', 'INVALID_LEDGER');
  assert(typeof r.reference === 'string', 'INVALID_REFERENCE');
  assert(typeof r.postedAt === 'string' && /\+07:00$/.test(r.postedAt), 'INVALID_TIME');
  assert(Number.isFinite(Date.parse(r.postedAt)), 'INVALID_TIME');
};
const cut = Date.parse('2026-06-30T18:00:00+07:00');
const inScope = r => r.system === 'S1' && ['A','B'].includes(r.company) &&
  r.fiscalYear === '2026' && r.ledger === '0L' &&
  Date.parse(r.postedAt) >= Date.parse('2026-06-01T00:00:00+07:00') &&
  Date.parse(r.postedAt) <= cut;
const groups = rows => {
  const m = new Map();
  for (const r of rows) {
    validateRow(r);
    const k = key(r);
    if (!m.has(k)) m.set(k, []);
    m.get(k).push(r);
  }
  return m;
};
const uniqueMap = (rows, label) => {
  const m = groups(rows);
  for (const [,rs] of m) assert(rs.length === 1, label + '_DUPLICATE');
  return new Map([...m].map(([k,rs]) => [k,rs[0]]));
};
const stats = rows => {
  const g = groups(rows);
  const sum = predicate => rows.filter(predicate).reduce((s,r) => s+r.signed,0);
  return {
    rows:rows.length, keys:g.size, duplicates:rows.length-g.size,
    A:sum(r=>r.company==='A'), B:sum(r=>r.company==='B'),
    positive:sum(r=>r.signed>0), negative:sum(r=>r.signed<0),
    net:sum(()=>true)
  };
};
const compare = (exp, actual) => {
  const e = uniqueMap(exp,'EXPECTED');
  const a = groups(actual);
  const missing = [...e.keys()].filter(k=>!a.has(k));
  const extra = [...a.keys()].filter(k=>!e.has(k));
  const changed = [...e].filter(([k,r]) =>
    a.has(k) && a.get(k).length===1 && payload(r)!==payload(a.get(k)[0])
  ).map(([k])=>k);
  const outside = actual.filter(r=>!inScope(r)).map(key);
  const s = stats(actual);
  return {
    ...s, missing:missing.length, extra:extra.length,
    changed:changed.length, outside:outside.length,
    missingKeys:missing, extraKeys:extra, changedKeys:changed,
    pass:missing.length===0 && extra.length===0 && changed.length===0 &&
      outside.length===0 && s.duplicates===0 && s.rows===exp.length
  };
};
const signature = rows => JSON.stringify(rows.map(r=>[key(r),payload(r)]).sort());
const mergeReplay = (target,incoming) => {
  const base = uniqueMap(target,'TARGET');
  uniqueMap(incoming,'INCOMING');
  for (const r of target) assert(inScope(r),'TARGET_OUTSIDE_SCOPE');
  // All mutations are to a private copy. A conflict returns no candidate.
  const next = new Map([...base].map(([k,r])=>[k,clone(r)]));
  let inserted=0, identical=0;
  for (const r of incoming) {
    validateRow(r);
    assert(inScope(r),'INCOMING_OUTSIDE_SCOPE');
    const k=key(r);
    if (!next.has(k)) { next.set(k,clone(r)); inserted++; }
    else {
      assert(payload(next.get(k))===payload(r),'CONFLICT_SAME_KEY');
      identical++;
    }
  }
  return {rows:[...next.values()],inserted,identical};
};
const byId = id => clone(source.find(r=>r.id===id));
const t0 = [byId('A1')];
const t2 = mergeReplay(t0,[byId('A2')]).rows;
const t3p = mergeReplay(t2,[byId('B1')]).rows;
const retry3 = mergeReplay(t3p,[byId('B1'),byId('B2')]);
const t3 = retry3.rows;
assert(retry3.inserted===1 && retry3.identical===1,'PARTIAL_REPLAY_ACCOUNTING');
assert(compare(expected,t3).pass,'FULL_RECOVERY');
assert(signature(t0)===signature([byId('A1')]),'INPUT_NOT_MUTATED');
assert(signature(mergeReplay(t3,source).rows)===signature(t3),'REPLAY_FULL_SAME');
assert(signature(mergeReplay(t3,[...source].reverse()).rows)===signature(t3),'ORDER_INVARIANT');
const cases = {
  A:t0,
  B:t2,
  C:[...t3p,byId('B1'),byId('B2')],
  D:t3,
  E:[...t3,...source.map(clone)],
  F:[byId('A1'),byId('A1'),byId('A2'),byId('A2'),byId('B1'),byId('B2')],
  G:source.map(r=>({...clone(r),signed:r.id==='A1'?130:r.id==='B1'?65:r.signed})),
  H:source.map(r=>({...clone(r),document:r.id==='B2'?'62999':r.document})),
  I:[...t0,...source.map(clone)]
};
const expectedMatrix = {
  A:[1,1,0,120,0,120,3,0,0], B:[2,2,0,0,0,0,2,0,0],
  C:[5,4,1,0,195,195,0,0,0], D:[4,4,0,0,120,120,0,0,0],
  E:[8,4,4,0,240,240,0,0,0], F:[6,4,2,0,120,120,0,0,0],
  G:[4,4,0,10,110,120,0,0,2], H:[4,4,0,0,120,120,1,1,0],
  I:[5,4,1,120,120,240,0,0,0]
};
for (const [name,rows] of Object.entries(cases)) {
  const c=compare(expected,rows);
  const actual=[c.rows,c.keys,c.duplicates,c.A,c.B,c.net,c.missing,c.extra,c.changed];
  assert(same(actual,expectedMatrix[name]),'MATRIX_'+name+':'+JSON.stringify(actual));
  assert(c.pass===(name==='D'),'PASS_ONLY_D_'+name);
}
assert(same(stats(source),{
  rows:4,keys:4,duplicates:0,A:0,B:120,positive:240,negative:-120,net:120
}),'SOURCE_ARITHMETIC');
assert(stats(t3p).net===75 && compare(expected,t3p).missing===1,'PARTIAL_NOT_CERTIFIED');
const beforeConflict=signature(t3p);
const conflict={...byId('B1'),signed:76};
mustThrow(()=>mergeReplay(t3p,[byId('B2'),conflict]),'CONFLICT_SAME_KEY');
assert(signature(t3p)===beforeConflict,'NO_PARTIAL_RETURN_ON_CONFLICT');
mustThrow(()=>mergeReplay([...t0,...t0],[byId('A2')]),'TARGET_DUPLICATE');
mustThrow(()=>mergeReplay(t0,[byId('B1'),byId('B1')]),'INCOMING_DUPLICATE');
mustThrow(()=>mergeReplay(t0,[{...byId('B1'),company:'C'}]),'INCOMING_OUTSIDE_SCOPE');
mustThrow(()=>compare(expected,[{...byId('B1'),item:null}]),'INVALID_KEY_item');
mustThrow(()=>compare(expected,[{...byId('B1'),signed:null}]),'INVALID_AMOUNT');
mustThrow(()=>compare(expected,[{...byId('B1'),signed:'75'}]),'INVALID_AMOUNT');
mustThrow(()=>compare(expected,[{...byId('B1'),currency:'USD'}]),'INVALID_UNIT');
mustThrow(()=>compare([...expected,clone(expected[0])],t3),'EXPECTED_DUPLICATE');
assert(compare(expected,[...t3,{...byId('B1'),company:'C'}]).outside===1,'OUTSIDE_NOT_FILTERED_AWAY');
const absAmounts=source.map(r=>({...clone(r),signed:Math.abs(r.signed)}));
assert(stats(absAmounts).net===360 && !compare(expected,absAmounts).pass,'DOUBLE_SIGN_ERROR');
// Independent extension Z: not a fifth row silently added to DT-06.
const zero=row('Z0','B','62003','17:55','SYN_ZERO',0);
const expectedZ=[...expected,clone(zero)];
assert(stats(expectedZ).net===120 && compare(expectedZ,t3).missing===1,'ZERO_PRESENCE');
// Independent extension S2: a new legitimate document may share an amount.
const b3=row('B3','B','62004','17:56','SYN_NEW_B3',75);
const expectedS2=[...expected,clone(b3)];
const correctS2=mergeReplay(t3,[b3]).rows;
assert(compare(expectedS2,correctS2).pass && stats(correctS2).net===195,'TWO_VALID_75');
const distinctAmount=[...new Map(correctS2.map(r=>[r.signed,r])).values()];
assert(distinctAmount.length===4 && !compare(expectedS2,distinctAmount).pass,'AMOUNT_NOT_IDENTITY');
const ctx={manifest:'DT06_C18',rule:'R2_KEEP_SIGNED',scope:'S1|A,B|2026|06|0L',cut:'2026-06-30T18:00:00+07:00'};
const proof=(window,pass=true)=>({window,pass,...ctx});
const contextMatches=x=>Object.keys(ctx).every(k=>x[k]===ctx[k]);
const certifiedPrefix=proofs=>{
  const m=new Map();
  for (const p of proofs) {
    assert(['L1','L2','L3'].includes(p.window),'INVALID_WINDOW');
    assert(!m.has(p.window),'DUPLICATE_WINDOW_PROOF');
    m.set(p.window,p);
  }
  let n=0;
  for (const w of ['L1','L2','L3']) {
    const p=m.get(w);
    if (!p || !p.pass || !contextMatches(p)) break;
    n++;
  }
  return n;
};
const fullProof=[proof('L1'),proof('L2'),proof('L3')];
assert(certifiedPrefix(fullProof)===3,'FULL_PREFIX');
assert(certifiedPrefix([proof('L1'),proof('L3')])===1,'NO_SKIP_L2');
assert(certifiedPrefix([proof('L1'),{...proof('L2'),rule:'R1_BAD_NEGATIVE_FILTER'},proof('L3')])===1,'OLD_RULE_NOT_PROOF');
assert(certifiedPrefix([proof('L1'),proof('L2'),proof('L3',false)])===2,'PARTIAL_L3_NOT_PROOF');
mustThrow(()=>certifiedPrefix([proof('L1'),proof('L1')]),'DUPLICATE_WINDOW_PROOF');
const ready=(actual,context,proofs)=>contextMatches(context) &&
  compare(expected,actual).pass && certifiedPrefix(proofs)===3;
assert(ready(t3,ctx,fullProof),'READY_FIXTURE');
assert(!ready(t2,ctx,fullProof),'PROOF_LABEL_NOT_DATA');
assert(!ready(t3,{...ctx,manifest:'DT06_OTHER'},fullProof),'CONTEXT_IS_GATE');
assert(!ready(t3,ctx,[proof('L1'),proof('L2')]),'DATA_NOT_WINDOW_PROOF');
const scopes={'U-A':['A'],'U-B':['B'],'U-AB':['A','B'],'U-0':[]};
const view=(actual,principal)=>{
  assert(Object.hasOwn(scopes,principal),'UNKNOWN_PERSONA');
  if (scopes[principal].length===0)
    return {decision:'NO_BUSINESS_DATA',rows:null,net:null};
  const rows=actual.filter(r=>scopes[principal].includes(r.company)).map(clone);
  return {decision:rows.length?'ALLOWED_ROWS':'ALLOWED_EMPTY',rows,
    net:rows.length?stats(rows).net:null};
};
assert(view(t3,'U-A').rows.length===2 && view(t3,'U-A').net===0,'A_NET_ZERO_NOT_EMPTY');
assert(view(t3,'U-B').rows.length===2 && view(t3,'U-B').net===120,'B_EXPECTED');
assert(view(t3,'U-AB').rows.length===4 && view(t3,'U-AB').net===120,'AB_EXPECTED');
assert(view(t0,'U-B').decision==='ALLOWED_EMPTY' && view(t0,'U-B').net===null,'B_BEFORE_EMPTY');
assert(view(t3,'U-0').rows===null && view(t3,'U-0').net===null,'NO_GRANT_NO_BUSINESS_DATA');
assert(view(t3,'U-B').rows.every(r=>r.company==='B'),'NO_A_FOR_B');
console.log('DT06 source: rows4 keys4 A0 B120 pos240 neg-120 net120 MILLION_VND');
for (const [name,rows] of Object.entries(cases)) {
  const c=compare(expected,rows);
  console.log(name,JSON.stringify({rows:c.rows,keys:c.keys,copies:c.duplicates,
    A:c.A,B:c.B,net:c.net,missing:c.missing,extra:c.extra,changed:c.changed,pass:c.pass}));
}
console.log('retryL3 inserted1 identical1; certifiedPrefix3; SAP_RUNTIME_NOT_EXECUTED');
console.log('ALL_SYNTHETIC_RETRY_ASSERTIONS_PASSED');
```

### 6.1 Tự đối chiếu đầu ra

Mã in chín ca A–I theo cùng bảng ở mục 5.3. Chỉ D có `pass:true` đối với expected DT-06 đầy đủ. Các biến thể Z và S2 có expected riêng, không được cộng vào số liệu baseline bốn dòng.

Đặc biệt, lần retry từ T3p có `inserted=1`, `identical=1`. Đó là phép đếm của mô hình lab: B2 mới, B1 giao lại giống hệt. Nó không nói một metric hoặc một log SAP chắc chắn sẽ có hai cột với các giá trị ấy.

Khi thử xung đột, hàm xây candidate trên bản sao; nó gặp B1=76 sau khi đã xét B2 nhưng không trả candidate. Input T3p không đổi. Thử nghiệm chứng minh tính chất của hàm trong bộ nhớ, không chứng minh rollback, transaction hoặc exactly-once trên hệ thống phân tán.

### 6.2 Những gì oracle cố ý chưa làm

- Không truy vấn CDS, không kiểm retention hay khả năng đọc lại tại cut ở nguồn thật.
- Không xác thực manifest, chữ ký duyệt, version runtime hoặc log ID.
- Không mô hình hóa update/delete, version cùng key và giao hàng khác thứ tự ở nhiều phân vùng.
- Không mô phỏng worker crash, commit bền vững, khóa writer hoặc một thời điểm toàn cục nhất quán.
- Không áp dụng DAC thật; `view` chỉ đọc một allowlist tổng hợp và không đại diện cho HTTP response hay UI SAP.
- Không lưu audit ra ngoài bộ nhớ và không đảm bảo bản export đã tải trước đây bị thu hồi.

Các giới hạn này là lý do phải giữ một cổng runtime/consumer riêng. Không được “bù” phần thiếu bằng cách viết rằng đã chạy tenant hoặc đã được owner duyệt.

## 7. Checkpoint và bằng chứng sau một lần lỗi

### 7.1 Ba mốc thường bị gộp sai

| Mốc | Nghĩa trong hồ sơ phục hồi | Ví dụ DT-06 |
|---|---|---|
| Đã nhận/đã quan sát | Có bằng chứng một phần đầu vào hoặc output đã xuất hiện | B1 hiện trong mảng T3p |
| Đã kết thúc kỹ thuật | Tác vụ thực thi đã đạt trạng thái kết thúc theo engine | Không tự suy từ T3p; cần log thực tế ngoài lab |
| Đã chứng nhận | Đã đối chiếu đúng cut, rule, khóa/payload và phạm vi | L3 chỉ được chứng nhận khi đủ B1/B2 và không lặp |

Một marker “lượt cuối nhìn thấy=L3” không chứng minh L2 đã được kiểm. Hàm `certifiedPrefix` yêu cầu một prefix liên tục L1→L2→L3 theo đúng context của lab. L1 và L3 đúng nhưng thiếu L2 chỉ tạo prefix1. Đây là cách phơi bày khoảng hở, không phải chỉ dẫn viết cơ chế checkpoint thay SAP.

### 7.2 L2 bị sai quy tắc phải có hồ sơ riêng

Giả sử nhật ký kỹ thuật R1 ghi L2 Completed với zero output. Không được đổi `pass=true` trong hồ sơ đối soát chỉ vì task đã Completed. Bằng chứng phải chỉ rõ nguồn có A2 và quy tắc đã loại A2; đồng thời ghi phiên bản sửa R2 và output được đọc lại sau phục hồi.

Nếu R2 làm thay đổi các bước phía trước, cần đánh giá tác động và cách tái lập được hỗ trợ. Không giả rằng retry một run cũ tự động dùng bản cấu hình mới, cũng không giả rằng nó cố định mọi tham số hoặc đọc cùng một snapshot. Những điều chưa được tài liệu và môi trường chứng minh phải ghi là chưa xác minh.

### 7.3 Nhật ký có grain của attempt

| Hồ sơ tổng hợp | Quy tắc | Điều đã biết về output | Điều chưa được phép kết luận |
|---|---|---|---|
| OBS_L1_OLD | R1 | Có A1 đúng khóa/payload tại T0 | Toàn kỳ đã đủ |
| OBS_L2_OLD | R1 | A2 bị lọc, output không đáp ứng hợp đồng | Thành công kỹ thuật là PASS dữ liệu |
| OBS_REC_L2 | R2 | T2 có A1/A2 | Có dữ liệu B hoặc đủ tới 18:00 |
| OBS_REC_L3_ATT1 | R2 | Theo điểm tiêm lỗi lab, T3p có B1 | Ngoài lab, timeout tự chứng minh commit |
| OBS_REC_L3_ATT2 | R2 | Đọc lại đủ B1/B2, đối chiếu T3 | Exactly-once hay độ bền của SAP đã được chứng minh |

Không gắn mỗi attempt thành một doanh thu mới. Tuy nhiên không xóa attempt cũ khi đã thành công về sau: người điều tra cần thấy lý do retry, kết quả trước/sau, phần giao nhau và kết luận đã thay đổi dựa vào bằng chứng nào.

### 7.4 Khi không còn khả năng dựng lại nguồn tại cut

Một kế hoạch bù thường thất bại ngay từ giả định “có thể đọc lại đúng ba dòng đó”. Nếu nguồn đã thay đổi, retention không còn, hoặc phân quyền đọc khác trước, không thể dùng một truy vấn gần đúng rồi tự gọi là DT06_C18.

Cần owner nguồn xác định ảnh hoặc cơ chế đối chiếu được hỗ trợ. Có thể phải lập manifest mới và expected mới. Trong khi chưa có, giữ UNKNOWN về độ đầy đủ tại mốc cũ; không tiến checkpoint chỉ để lịch hôm sau chạy tiếp. Bài không chỉ định cách sửa log nội bộ, tạo dữ liệu thay nguồn hoặc truy cập vượt quyền.

## 8. Sản phẩm mẫu: biên bản phục hồi có thể kiểm tra lại

### 8.1 Đầu vào, xử lý và đầu ra

Chủ sản phẩm nhận T0 với grand total120 nhưng phát hiện A/B sai. Nhóm phân tích dùng bảng nguồn DT06_C18 xác định missing keys A2/B1/B2. Nhóm phát triển giải thích R1 lọc âm, đề xuất R2 giữ dấu có sẵn. Nhóm vận hành chuẩn bị phương án bù có giới hạn và kiểm writer/lịch, thay vì coi một lần retry toàn chain là lời giải mặc định.

Trong mô hình, bù A2 tạo T2 và tiếp tục HOLD. Khi L3 gián đoạn ở T3p, giữ bằng chứng attempt rồi đưa lại B1/B2 qua chính sách nhận lại đã khai báo. Candidate T3 có bốn khóa. Oracle so hai phía key/payload, kiểm A/B, positive/negative, replay và các persona, sau đó mới cho PASS riêng fixture.

Đầu ra giao nhận gồm: hợp đồng nguồn/cut/rule; bảng khóa thiếu ban đầu; ma trận A–I; biên bản T0/T2/T3p/T3; kết quả replay; vector bằng chứng L1/L2/L3; và danh sách điều kiện runtime còn mở. Không có output nào trong số đó là một phiếu đã thực thi SAP.

### 8.2 Lý do của các quyết định thiết kế

| Quyết định | Vì sao cần | Phản ví dụ nếu bỏ |
|---|---|---|
| Giữ full key và payload độc lập với attempt | Phân biệt giao lại với giao dịch mới | B1 bị cộng hai lần sau lỗi hoặc B3 hợp lệ bị khử vì cùng75 |
| Tách rule/cut khỏi trạng thái task | L2 hoàn tất dưới quy tắc sai vẫn thiếu A2 | Retry phía sau bỏ qua lỗi nghiệp vụ phía trước |
| Đối chiếu company và tổng dương/âm | Grand total T0 đã bằng120 | A cao120/B thấp120 không được phát hiện |
| Giữ replay conflict thay vì last-write-wins | Không có thứ tự nguồn cho payload mâu thuẫn tại cùng cut | B1=75 hoặc76 được chọn theo thứ tự mạng |
| Chứng nhận prefix sau readback | Thấy L3 không chứng minh L2 đủ | Marker vượt qua khoảng hở rồi mất khả năng bù |
| Giữ cổng quyền và runtime riêng | Oracle không mô phỏng consumer hay commit thật | Dùng PASS cục bộ để công bố báo cáo sai audience |

**Nhánh ngoại lệ:** Nếu source cut không tái lập được, trả UNKNOWN và giữ cửa phát hành. Nếu cùng key khác payload, trả HOLD xung đột. Nếu có writer giao nhau, giao owner điều phối trước hành động. Nếu chỉ có L2 đã sửa, vẫn HOLD vì B còn thiếu. Không chữa các nhánh này bằng cách đổi expected cho khớp actual.

### 8.3 Biên bản tổng hợp ở T3

```text
Artifact: LAB_DT06_RETRY_09 / SYNTHETIC_IN_MEMORY
Source manifest: DT06_C18
Period: 06/2026; ledger0L; timezone UTC+07:00
Cut: 2026-06-30 18:00:00+07:00
Unit: MILLION_VND; no tax or currency conversion
Key: system+company+fiscalYear+document+item
Rule considered: R2_KEEP_SIGNED
Before: T0 rows1/keys1; A120/B0/net120; missing3
After L2 only: T2 rows2/keys2; A0/B0/net0; missing2; HOLD
Injected partial state: T3p rows3/keys3; A0/B75/net75; missing1
Retry L3 in model: B1 identical; B2 inserted
After: T3 rows4/keys4; duplicates0; missing0; extra0; changed0; outside0
Controls: A0; B120; positive240; negative-120; net120
Repeat same full input: unchanged business state, rows4/keys4
Synthetic proof prefix: L1,L2,L3 at the same context
Persona results: U-A two rows/net0; U-B two/net120; U-AB four/net120
U-0: no business payload under the lab policy
Decision: PASS for this fixture and specified assertions only
SAP runtime: NOT EXECUTED
Runtime/consumer release: HOLD pending authorized evidence
```

Không thay biên bản T0 bằng biên bản T3 rồi mất lịch sử. Không dùng mã `LAB_DT06_RETRY_09` hoặc các OBS ở trên như log ID thật. Khi chưa có thời gian truy vấn hay người xác nhận thực tế, để “chưa quan sát”, không điền một con số cho đủ mẫu.

### 8.4 Bằng chứng tối thiểu để xem xét ngoài lab

Một người khác phải đọc được kết luận mà không cần tin người bấm Run. Hồ sơ ngoài lab cần có đúng phạm vi được phép chia sẻ:

- Object/space, chain/task và hành động khôi phục cụ thể được owner duyệt.
- Định nghĩa được duyệt, bản runtime, tham số và settings có hiệu lực cho từng lần quan sát.
- Nguồn/cut/rule và cơ chế bảo đảm ảnh đối chiếu; nếu không có, giới hạn kết luận tương ứng.
- Run/child log tương quan trước/sau và trạng thái cuối đã đọc lại; không trộn run của ngày khác.
- Expected, actual readback, key differences, payload differences, count và tổng có dấu theo company.
- Writer/lịch tiếp theo, điều kiện phục hồi hữu hạn, owner ngoại lệ và cổng công bố.
- Persona/consumer thực sự cần dùng, policy version và kết quả đúng scope; không dùng admin thay người xem.

Chỉ giữ dữ liệu cần cho đối soát; không đưa secret, token, connection string, định danh cá nhân thật hoặc chứng từ ngoài audience vào bằng chứng học tập.

### 8.5 Bộ tiêu chí chấp nhận cho sản phẩm mẫu

Các tiêu chí sau áp dụng riêng hợp đồng DT06_C18/R2 và candidate trong bộ nhớ. “Khi” là bước kiểm của mô hình hoặc tình huống đánh giá hồ sơ, không phải ủy quyền thao tác hệ thống thật.

| Mã | Cho trước (Given) | Khi (When) | Thì (Then) |
|---|---|---|---|
| AC-01 | T0 chỉ có A1; expected có bốn full key tại cut18:00 | Đối chiếu khóa và tổng theo công ty | Thiếu A2/B1/B2; A lệch+120, B lệch-120; net120 trùng nguồn nhưng giữ HOLD |
| AC-02 | T0 và A2 đúng payload dưới R2 | Candidate nhận riêng A2 rồi được đọc lại | T2 có hai khóa, A0/B0/net0; còn thiếu B1/B2, chưa chứng nhận đủ L3 hoặc công bố |
| AC-03 | T3p có A1/A2/B1; incoming B1/B2 cùng ảnh | Áp dụng hợp đồng nhận lại rồi replay cùng phạm vi | Lượt đầu inserted1/identical1; T3 bốn dòng/bốn khóa, A0/B120, dương240/âm-120/ròng120; replay giữ nguyên dữ liệu |
| AC-04 | T3p và incoming B2 rồi B1=76 tại cùng cut | Kiểm cùng key khác payload | Ném CONFLICT_SAME_KEY, không trả candidate chứng nhận; input vẫn ba dòng/net75; không suy rollback SAP |
| AC-05 | T3 đúng dữ liệu nhưng chỉ có proof L1/L3 cùngR2 | Đánh giá tính liên tục của bằng chứng | Prefix chỉ1; nhãn L2 Completed/R1 không thay proofR2; chỉ chứng nhận prefix3 sau bằng chứng L2 đúng context |
| AC-06 | U-B chỉ được B; consumer trả cả A/B nhưng tổng vẫn120 | So tập key được phép, không chỉ tổng | Hai keyA là ngoài quyền dù A bù trừ0; oracle đúng cũng không thay chứng cứ identity/runtime/consumer và không cho phát hành thật |

## Lỗi thường gặp và cách sửa

| Cách làm hoặc biểu hiện | Vì sao sai trong DT-06 | Cách sửa trong hồ sơ thiết kế |
|---|---|---|
| Tổng120 nên coi T0 đã đủ | Ba key thiếu, A/B sai bù nhau | So key và company trước khi xét grand total |
| Retry task thất bại sẽ tự sửa mọi bước trước | L2 có thể được đánh dấu thành công dưới R1 sai | Chỉ rõ phần cần tái lập, tác động rule mới và cơ chế được hỗ trợ |
| Timeout nghĩa là không ghi gì | T3p được đặt có B1, ngoài đời cần xác minh | UNKNOWN cho tới khi readback đủ, chuẩn bị nhận lại phần giao |
| Append lại L3 | B1 có thể bị cộng hai lần | Kiểm key/payload và chính sách ghi thật trước đề xuất |
| Đưa attempt vào khóa current | Mỗi lần giao trở thành dòng nghiệp vụ mới | Tách attempt log và grain current |
| DISTINCT amount để bỏ lặp | S2 có B1/B3 đều75 và đều hợp lệ | Dùng full key, không dùng số tiền làm định danh |
| Giữ bản đến cuối của cùng key | Không có bảo đảm bản đó đúng cut | HOLD xung đột và xin bằng chứng nguồn đúng phạm vi |
| Chỉ kiểm A=0 | Nhân cả A1/A2 vẫn cho A=0 | Kiểm dòng, multiplicity, positive/negative và payload |
| Nâng mốc vì đã thấy L3 | L2 có thể chưa đủ hoặc còn rule cũ | Chứng minh prefix cùng context, không đổi watermark thật bằng tay |
| Reset/xóa đích để loại lịch sử lỗi | Có thể ảnh hưởng phạm vi và bằng chứng khác | Đánh giá tác động, owner và phương án phục hồi riêng; lab không thực hiện |
| Bỏ qua quyền vì dữ liệu đúng | U-B tổng120 có thể vẫn nhận nhầm A | So tập allowed key theo persona và đúng consumer |
| Ghi SAP PASS khi oracle đạt | Chưa kiểm kết nối, commit, runtime, quyền và consumer | Ghi PASS_FIXTURE cùng danh sách UNKNOWN/HOLD còn lại |

## Bài thực hành

Các bài chỉ dùng số liệu tổng hợp, không thao tác SAP. Giữ từng ca riêng, không cộng dồn thay đổi của bài này vào bài khác. Tự tính trước khi mở đáp án.

### Bài 1. Chọn phạm vi cần phục hồi

**Đầu vào:** T0 có A1; log kỹ thuật ghi L1 Completed, L2 Completed với output0 dưới R1, L3 chưa chạy. Người vận hành đề nghị Retry Latest Run rồi kết luận “phần trước đã thành công nên không cần kiểm”.

**Đầu ra:** Danh sách ba key thiếu và nguyên nhân; expected sau sửa L2 riêng; lý do retry phần thất bại phía sau chưa đủ chứng minh phục hồi. Viết hai điều kiện phải xác minh trước hành động và một câu kết luận chưa vượt bằng chứng.

### Bài 2. Phục hồi sau một lần ghi không rõ kết quả

**Đầu vào:** Trong mô hình, T3p có A1/A2/B1. Incoming lần thử lại là B1/B2. So hai lựa chọn độc lập: append và `mergeReplay`.

**Đầu ra:** Với mỗi lựa chọn, tính dòng, key, bản sao dư, A/B/ròng. Với `mergeReplay`, tách inserted và identical. Thử thêm trường hợp incoming là B2 rồi B1=76; chỉ rõ trạng thái của input và candidate có được trả hay không.

### Bài 3. Cả tổng công ty đều đúng nhưng vẫn sai

**Đầu vào:** Actual có A1/A1/A2/A2/B1/B2. Không có dòng ngoài scope. Đối chiếu với expected DT-06 bốn dòng.

**Đầu ra:** Tính dòng/key/duplicates, positive/negative/net và A/B. Chỉ ra cổng nào bắt lỗi; giải thích vì sao hai tổng company đúng chưa đủ. Nêu một phép join có thể sinh dạng nhân dòng đó nếu danh mục tham chiếu không duy nhất.

### Bài 4. Hai hợp đồng mới không được chữa bằng DISTINCT

**Đầu vào:** Hai ca riêng. Z thêm chứng từ tổng hợp B0=0, key62003/10. S2 thêm chứng từ B3=75, key62004/10. Cả hai thuộc đúng scope/cut, có expected riêng; không phải sửa baseline DT-06.

**Đầu ra:** Số dòng và tổng ròng đúng của Z/S2. Với Z, actual vẫn là T3: cổng nào không đổi và cổng nào phải thất bại? Với S2, nếu khử trùng amount làm mất một dòng75 thì kết quả còn mấy dòng, tổng bao nhiêu, vì sao đó không phải chống replay đúng?

### Bài 5. Mốc cuối lớn nhất không có nghĩa liên tục

**Đầu vào:** Dữ liệu T3 đúng. Hồ sơ chỉ có proof L1 và L3 cùng contextR2; L2 có một nhãn Completed của R1. Một người muốn ghi đã đủ L3. Sau đó bổ sung proof L2/R2 thật sự đã đối chiếu, nhưng chưa có readback consumer.

**Đầu ra:** Prefix trước/sau; các cổng dữ liệu, chứng nhận lượt và runtime. Viết tiêu chí nghiệm thu ngắn không diễn giải `certifiedPrefix` thành watermark SAP hoặc bằng chứng đã được phát hành.

### Bài 6. Tách quyền khỏi dữ liệu rỗng và tổng0

**Đầu vào:** U-A chỉ có A, U-B chỉ có B, U-AB có A/B, U-0 không được cấp dữ liệu. Xét T0 và T3 riêng. Một consumer cho U-B T3 nhận cả A1/A2/B1/B2 nhưng hiển thị grand total120.

**Đầu ra:** Expected count/net của U-A/U-B/U-AB ở T3; khác biệt U-B/T0, U-A/T3 và U-0/T3; key ngoài quyền của consumer sai. Viết biên bản ngắn khi oracle quyền đúng nhưng chưa có identity/runtime/consumer thực tế, không yêu cầu mở rộng quyền để thử.

<details>
<summary>Đáp án gợi ý cho sáu bài thực hành</summary>

**Bài 1.** Thiếu S1/A/2026/61002/10; S1/B/2026/62001/10; S1/B/2026/62002/10. A2 thiếu do lọc âm; B1/B2 thiếu vì L3 không chạy. Sau L2 đúng: hai dòng/hai key, A0/B0/net0, vẫn thiếu hai B. Retry bỏ qua task đã thành công không tự xác minh output L2 theo hợp đồng mới. Cần xác minh bản runtime/settings và cut/khả năng đọc lại nguồn; đồng thời điều phối writer và phê duyệt phạm vi. Chỉ kết luận đã xác định phần thiếu và phương án dự kiến, chưa xác nhận phục hồi SAP.

**Bài 2.** Append: năm dòng/bốn key, duplicate1; A0/B195/net195. Merge lab: bốn dòng/bốn key, duplicate0; A0/B120/net120; inserted1(B2), identical1(B1). Với B2 rồi B1=76, hàm ném CONFLICT_SAME_KEY. T3p input vẫn ba dòng/net75; không trả candidate đã thêm riêng B2. Tính chất trên bản sao trong bộ nhớ không chứng minh rollback engine SAP.

**Bài 3.** Sáu dòng/bốn key, duplicate2. Positive=360, negative=-240, net120; A0/B120. Cổng multiplicity và số dòng giữ HOLD, dù key presence không thiếu/thừa và cả tổng company khớp. Nếu tham chiếu INV-A có hai bản và cả A1/A2 ghép vào hai bản, output có thể nhân cả gốc lẫn đảo. Phải kiểm tính duy nhất của đối tác và số bản mỗi full key, không chữa bằng DISTINCT amount.

**Bài 4.** Z có năm dòng/năm key, net120. T3 bỏ B0 vẫn net120 nhưng thiếu một key, không PASS. S2 có năm dòng/năm key, A0/B195/net195. Bỏ một dòng75 bằng khử amount còn bốn dòng/net120, mất một key hợp lệ. Manifest/expected của hai ca tách biệt; không đổi expected DT-06 hay gọi B3 là duplicate chỉ vì giống tiền B1.

**Bài 5.** Proof L1/L3 cùngR2 nhưng không có L2/R2 chỉ cho prefix1. Nhãn Completed R1 của L2 không thay proof dữ liệuR2. Sau khi có đủ proof đúng context, prefix3; T3 đúng thì PASS riêng kiểm dữ liệu/lượt của fixture. Consumer và runtime vẫn UNKNOWN/HOLD. Tiêu chí: với cùng cut/rule/scope và bằng chứng đủ L1–L3, khi readback khớp đủ bốn key/payload và mọi phép kiểm, mới chứng nhận đúng phạm vi đó; cổng phát hành thật cần bằng chứng runtime/quyền riêng.

**Bài 6.** T3: U-A hai dòng/net0; U-B hai/net120; U-AB bốn/net120. U-B/T0 có quyền nhưng ảnh đích thiếu B, nên allowed-empty trong lab, khác hai dòng A bù trừ và khác U-0 không được cung cấp payload nghiệp vụ. Consumer sai cho U-B có hai keyA ngoài quyền, dù total vẫn120. Biên bản có thể ghi “PASS fixture theo allowlist; consumer/runtime UNKNOWN, giữ HOLD phát hành; cần owner xác nhận identity/policy và bằng chứng đọc đúng đường đã được phép”. Không dùng admin, đổi role hoặc cấp quyền tạm thay kiểm đúng audience.

</details>

## Câu hỏi tự kiểm tra

1. Một phép nhận dữ liệu lặp ổn định có đủ chứng minh ảnh đích đúng không? Nêu điều còn phải so độc lập.
2. Vì sao nhãn Completed ở một bước trước không bảo đảm retry bước thất bại sau sẽ phục hồi đầy đủ nghiệp vụ?
3. Cột ledger0L trong DT-06 có vai trò gì nếu khóa đã được quy định gồm năm thành phần? Vì sao không tự đổi hợp đồng khóa?
4. Số record ghi trong run và số active record ở target trả lời hai câu hỏi nào khác nhau? Có được đồng nhất chúng với inserted của oracle không?
5. Vì sao không dùng thời điểm lớn nhất đã thấy làm mốc chứng nhận khi bằng chứng giữa các lượt còn hở?
6. Nếu cùng key nhận amount khác ở một snapshot mới hợp lệ, vì sao không được dùng nguyên hợp đồng mergeReplay bất biến của bài để kết luận dữ liệu mới sai?
7. Tại sao tổng0, không có dòng được trả và không được cấp dữ liệu phải được ghi thành ba kết luận khác nhau?

<details>
<summary>Đáp án gợi ý cho bảy câu hỏi tự kiểm tra</summary>

**Câu 1.** Không. Quy tắc lọc hết số âm vẫn có thể tạo cùng một output qua mọi lần lặp. Phải so với expected độc lập tại cùng manifest/cut/rule/scope, gồm key, payload, multiplicity và số liệu nghiệp vụ, thay vì chỉ so output với chính nó.

**Câu 2.** Completed mô tả kết quả thực thi, không chứng nhận hợp đồng dữ liệu. Retry chain có thể bỏ qua phần đã thành công; vì vậy bước trước lọc mất A2 dưới R1 vẫn cần phương án tái lập và bằng chứng riêng, không được giả rằng retry phía sau sửa hộ.

**Câu 3.** Ledger0L là điều kiện phạm vi và trường payload phải đối chiếu, còn identity chuẩn của DT-06 vẫn là system/company/fiscalYear/document/item. Tự thêm hoặc bớt trường khóa có thể che một payload sai hoặc gộp hai danh tính; ngoài tình huống này phải dùng hợp đồng nguồn thực sự được xác nhận, không khái quát khóa lab cho mọi SAP object.

**Câu 4.** Số record trong run phản ánh lượng ghi theo định nghĩa metric, còn active record mô tả trạng thái bảng trước/sau. Chúng không nhất thiết là số giao dịch mới: incoming có phần giao, cập nhật hoặc cách đếm riêng của engine. Inserted của hàm lab chỉ là biến do bài thiết kế, không phải lời tiên đoán metric runtime.

**Câu 5.** Thời điểm cuối chỉ cho biết đã quan sát một đoạn phía sau, không chứng minh các đoạn trước đầy đủ và đúng quy tắc. Prefix phải liên tục trong cùng context; giữ HOLD cho khoảng hở hoặc UNKNOWN cho bằng chứng thiếu, không tự nâng watermark thật để lấp hồ sơ.

**Câu 6.** Hàm lab chỉ nhận lại ảnh bất biến: cùng key phải cùng payload. Snapshot mới hợp lệ là một hợp đồng khác, cần expected, version/thứ tự và quy tắc update/delete phù hợp trước khi nghiệm thu. Không chọn bản đến cuối bằng thời gian mạng, cũng không gắn nhãn dữ liệu mới sai chỉ vì nó khác ảnh cũ.

**Câu 7.** Tổng0 có thể do hai dòng hợp lệ bù trừ như A tạiT3; không có dòng có thể do ảnh đích thiếu B như U-B/T0 dù được phép; U-0 không được cấp payload nghiệp vụ. Ba trường hợp khác về dữ liệu và quyền, nên phải kiểm tập dòng, policy và đường consumer, không dùng một ô tổng để suy ngược.

</details>

## Checklist nghiệm thu

Checklist này phục vụ đánh giá hồ sơ hoặc kết quả lab. Mục cần môi trường thật mà chưa có bằng chứng phải ghi chưa đạt/UNKNOWN, không thực hiện hành động chỉ để đánh dấu đủ ô.

- [ ] Chốt đúng DT06_C18, kỳ06/2026, sổ0L, S1/A/B, cut18:00 UTC+07 và triệu VND; giữ nguyên dấu đảo, không trộn biến thể Z/S2 vào baseline.
- [ ] Nêu full key năm thành phần, payload phải so và grain current tách khỏi grain attempt; khóa null hoặc lặp phải bị phát hiện.
- [ ] Đọc được hiện trạng T0 hoặc trạng thái thực được phép quan sát trước đề xuất; timeout chưa rõ không bị coi là chưa ghi hoặc ghi thành công.
- [ ] Ghi rõ hành động khôi phục dự kiến, phần bị bỏ qua khi retry, rule cũ/mới và điều kiện runtime cần chứng minh; save không được coi là deploy.
- [ ] Xác định phạm vi tác động ghi, writer/lịch giao nhau và owner điều phối; không lấy bộ lọc nguồn làm bảo đảm chỉ xóa một lát đích.
- [ ] Đối chiếu missing/extra/changed/outside, dòng/khóa/multiplicity; thử ít nhất một ca tổng đúng nhưng vẫn thiếu hoặc nhân dòng.
- [ ] Bù đúng A2/B1/B2 trong mô hình và đạt bốn khóa; A0/B120, dương240/âm-120/ròng120, không phát hành khi chỉ đạt T2.
- [ ] Replay cùng phạm vi giữ nguyên trạng thái nghiệp vụ; cùng key khác payload phải HOLD, không ghi đè theo bản đến cuối hoặc suy rollback SAP.
- [ ] Giữ log từng attempt và rule, chứng nhận prefix L1-L3 cùng context sau readback; không biến certifiedPrefix thành watermark SAP.
- [ ] Phân biệt U-A hai dòng/net0, U-B hai/net120, U-AB bốn/net120 và U-0 không nhận payload; kiểm allowed key thay vì chỉ số tổng.
- [ ] Đánh dấu riêng fixture PASS và phần runtime/consumer/quyền chưa xác minh; không dùng admin, cấp quyền tạm hoặc thử export thật để thay bằng chứng.
- [ ] Hồ sơ cuối giữ lịch sử trước/sau, ngoại lệ, owner và điều kiện công bố; chỉ chia sẻ đúng audience, không chứa secret hoặc dữ liệu ngoài phạm vi.

## 9. Điều cần giữ khi chuyển sang một ca thật

Một phương án chạy lại đáng tin không chỉ có nút Retry. Nó có hợp đồng nguồn/cut/rule, trạng thái trước đã đọc lại, ranh giới tác động đích, expected độc lập và điều kiện chứng nhận sau từng phần. Trong DT-06, phải bù đúng ba dòng thiếu, giữ đủ bốn full key, A0/B120, positive240/negative-120/net120 triệu VND và lặp lại cùng phạm vi không nhân current.

Kết quả này không chứng minh một tenant đã đáp ứng. Đối với SAP thật, chỉ người có thẩm quyền mới quyết định hành động dựa trên tài liệu phiên bản, connection, loại task/space/table, settings, quyền và bằng chứng runtime tương ứng. Chưa đủ dữ kiện thì ghi UNKNOWN/HOLD rõ ràng, giữ lịch sử và giao đúng owner; không dùng thao tác rộng hơn để thay bằng chứng còn thiếu.

## Tài liệu tham khảo

Các nguồn SAP chính thức dưới đây được đối chiếu ngày **17/12/2026**. DT-06 do ngữ cảnh học tập cung cấp; các nhãn manifest, R1/R2, OBS, prefix, oracle và ma trận thử là thiết kế của bài, không phải giao diện/API hay bảo đảm phục hồi do SAP cung cấp. Khi áp dụng phải tra lại đúng phiên bản và đường nạp thực tế.

1. [Monitoring Task Chains](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/monitoring-task-chains-4142201.md): retry, log chain/child và ngữ cảnh người thực thi.
2. [Creating a Task Chain](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/d1afbc2b9ee84d44a00b0b777ac243e1.html?locale=en-US&version=cloud): cấu trúc task, auto-retry và cách đánh giá trạng thái.
3. [Saving and Deploying Objects](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/saving-and-deploying-objects-7c0b560.md): phân biệt design-time và runtime.
4. [Create or Add a Target Table to a Transformation Flow](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/create-or-add-a-target-table-to-a-transformation-flow-0950746.md): tác động ghi và điều kiện primary key.
5. [Watermarks](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/watermarks-890897f.md): watermark delta và tác động reset.
6. [Monitoring Flows](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/monitoring-flows-b661ea0.md): run details và giới hạn chạy đồng thời của flow.
7. [Metrics for Transformation Flows](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/metrics-for-transformation-flows-b42fa5b.md): số record theo run và active record target.
