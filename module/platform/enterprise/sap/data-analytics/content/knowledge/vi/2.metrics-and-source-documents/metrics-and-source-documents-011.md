# Lập bảng số kiểm soát theo công ty và kỳ

> Số tổng đúng không chứng minh báo cáo đúng: sai lệch giữa hai công ty có thể triệt tiêu khi cộng lên toàn doanh nghiệp. Bảng số kiểm soát phải cố định cùng phạm vi, kỳ, loại tiền, quy tắc và mốc dữ liệu, rồi đối chiếu cả số tiền lẫn các khóa chứng từ tạo nên từng ô.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Thiết kế khóa của một ô kiểm soát theo công ty, năm tài chính, kỳ, ledger và tiền tệ mà không trộn các phạm vi không tương thích.
- Tính số dòng, số khóa duy nhất, tổng dương, tổng âm và số ròng từ một bộ chứng từ nguồn đã chốt.
- Đối chiếu bảng nguồn với bảng đích, giữ lại ô thiếu và phát hiện sai phân bổ dù số tổng bằng nhau.
- Phân biệt số phát sinh trong kỳ với số dư tại một thời điểm, đồng thời xử lý nạp lại và điều chỉnh đến muộn.
- Viết hồ sơ nghiệm thu có bằng chứng truy nguồn, người xác nhận và phạm vi quyền cho từng kết quả công bố.

## 1. Bảng số kiểm soát trả lời câu hỏi gì?

Một bảng SAC hiển thị doanh thu tháng 11 là 200 triệu VND. Trước khi chấp nhận, cần hỏi:

1. Công ty nào đóng góp vào 200 và mỗi công ty bao nhiêu?
2. Kỳ này lấy theo ngày hóa đơn, ngày hạch toán hay một lịch quản trị riêng?
3. Đó là doanh thu thuần, tổng hóa đơn có thuế hay một số dư tài khoản?
4. Bao nhiêu dòng nguồn hợp lệ tạo nên số đó? Có chứng từ đảo, trả hàng hoặc điều chỉnh không?
5. Nguồn và đích đã cùng chứa đủ dữ liệu tới mốc nào?
6. Người đang xem có được phép thấy toàn bộ phạm vi dùng để tính 200 không?

**Bảng số kiểm soát** là sản phẩm bằng chứng trả lời các câu hỏi này bằng một tập khóa và các phép tính đã thỏa thuận. Nó không chỉ là một bảng tổng hợp đẹp hơn và không mặc nhiên là Bảng cân đối số phát sinh phục vụ báo cáo pháp định.

| Sản phẩm | Vai trò chính | Điều không được suy ra tự động |
|---|---|---|
| Bảng kiểm soát dữ liệu nguồn–đích | Chứng minh phạm vi và kết quả được bảo toàn qua các lớp | Không chứng minh mọi quy tắc kế toán đã đúng |
| Trial Balance hoặc báo cáo số dư G/L | Trình bày số liệu tài khoản theo thiết kế của báo cáo SAP | Không thay thế kiểm tra đầy đủ khóa của một luồng trích xuất khác |
| Báo cáo doanh thu quản trị | Trả lời một câu hỏi kinh doanh đã định nghĩa | Không mặc nhiên bằng phát sinh Có của toàn bộ G/L |
| Bảng điều khiển vận hành nạp | Cho biết tác vụ, thời gian, trạng thái xử lý | Tác vụ thành công không tự chứng minh số tiền và quyền đều đúng |

Tài liệu SAP Trial Balance mô tả khả năng xem số dư theo ledger, công ty và kỳ. Khi chọn báo cáo đó làm nguồn đối chiếu, phải ghi đúng biến thể, bộ lọc và định nghĩa số đo của nó; không lấy một ô số dư rồi so với một ô phát sinh chỉ vì cả hai có nhãn “tháng 11”. Xem [SAP Help — Trial Balance](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0fa84c9d9c634132b7c4abb9ffdd8f06/5fd7a355a1d07b43e10000000a4450e5.html).

## 2. Chốt hợp đồng của một ô trước khi tính tổng

### 2.1. Khóa kiểm soát có nhiều chiều hơn công ty và tháng

Hai chiều công ty–kỳ là trục trình bày chính, nhưng một ô còn phụ thuộc các điều kiện sau:

| Nhóm | Trường cần chốt | Vì sao cần |
|---|---|---|
| Ngữ cảnh nguồn | Hệ thống nguồn, client hoặc tenant phù hợp | Mã công ty và số chứng từ có thể lặp giữa các hệ thống |
| Tổ chức | Company code chuẩn và ánh xạ sang công ty báo cáo nếu có | Không dùng tên công ty thay khóa; không âm thầm chuyển dòng sang công ty khác |
| Lịch | Fiscal year variant, fiscal year, fiscal period; khoảng ngày khi cần | Cùng nhãn kỳ 11 có thể biểu diễn các khoảng ngày khác nhau |
| Kế toán | Ledger hoặc phạm vi sổ, tập tài khoản/chỉ tiêu | Hai sổ có thể mang các bút toán hoặc định giá khác nhau |
| Giá trị | Vai trò tiền tệ, mã tiền tệ, đơn vị, công thức dấu | Không cộng USD với VND hay số tiền giao dịch với tiền công ty |
| Phiên bản | Mã định nghĩa chỉ tiêu và phiên bản quy tắc | Cùng dữ liệu nhưng công thức khác không thuộc cùng một phép đối chiếu |
| Thời gian bằng chứng | Cutoff nguồn, mốc đích đã nhận, mã lượt kiểm soát | Phân biệt mất dữ liệu với dữ liệu chưa đến |
| Trạng thái phạm vi | Posted, parked, đảo/hủy, lựa chọn nghiệp vụ cụ thể | Không lọc theo một chữ “active” không có nghĩa chung |

Không nhất thiết lặp toàn bộ cột dài trên từng dòng giao diện. Có thể lưu thông tin chung trong phần đầu hồ sơ và dùng `control_run_id` để liên kết. Tuy nhiên, người nhận phải khôi phục được đầy đủ điều kiện của một ô từ hồ sơ đã lưu.

**Khóa lưu trữ đề xuất** trong một tình huống đã chuẩn hóa là:

```text
control_run_id + source_scope_id + metric_rule_id
+ ledger + company_code + fiscal_variant + fiscal_year + fiscal_period
+ currency_role + currency_code
```

Đây là mẫu thiết kế của bài, không phải khóa kỹ thuật có sẵn của một CDS view SAP. Cần kiểm tra schema và khả năng truy xuất thật ở hệ thống được triển khai.

### 2.2. Không dùng “năm của ngày” để suy ra năm tài chính

Trong một landscape nhiều nguồn hoặc có cấu hình lịch cho phép khác nhau, nếu A dùng lịch năm dương lịch, B dùng lịch năm tài chính bắt đầu tháng 4 thì `2026/011` của hai công ty không thể được xem là cùng tháng lịch một cách mặc định. Có hai cách hợp lệ:

- **Đối soát theo lịch nguồn:** giữ riêng variant, năm và kỳ của từng công ty; so nguồn–đích trong từng khóa đó.
- **Báo cáo theo lịch quản trị chung:** có bảng ánh xạ ngày/kỳ được phê duyệt, thêm khóa kỳ quản trị và kiểm tra lại nguồn theo chính ánh xạ ấy.

Không sửa dữ liệu nguồn cho “thẳng hàng” với tiêu đề giao diện. Kỳ đặc biệt cũng phải theo phạm vi được chốt, không gộp vào kỳ thường hoặc bỏ qua khi chưa xác nhận. Không suy rằng mọi edition cho đổi lịch tùy ý theo công ty hoặc ledger; cần kiểm tra ràng buộc của đúng hệ thống. Xem [SAP Help — Fiscal Year and Fiscal Year Variant](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0fa84c9d9c634132b7c4abb9ffdd8f06/7353d7531a4d424de10000000a174cb4.html).

### 2.3. Tiền công ty không đồng nghĩa mọi công ty dùng cùng đồng tiền

Một công ty có company code currency là VND, công ty khác có thể là USD. Cả hai cùng dùng một vai trò tiền tệ vẫn không cho phép cộng thành một tổng tiền có nghĩa.

Muốn có tổng chung cần chỉ rõ đồng tiền báo cáo, ngày và loại tỷ giá, nguồn tỷ giá, quy tắc làm tròn và trạng thái khi thiếu tỷ giá. Giữ số tiền nguồn song song để truy ngược. Trong phần thực hành chính bên dưới, mọi dòng đều là VND nên không có phép quy đổi; đây là giả định có chủ đích, không phải đặc tính chung của landscape SAP.

Tài liệu [SAP Datasphere — Define Measures](https://help.sap.com/docs/SAP_DATASPHERE/5a2cf6cf78ee4f03bbd49714d79d8559/903acb8d378d4984af8ad4f694d56529.html) là nơi kiểm tra cấu hình số đo, đơn vị/tiền tệ và hành vi tổng hợp. Cần xác nhận cấu hình của đúng mô hình, không suy rằng cột có kiểu số thì luôn có thể SUM.

## 3. Chọn số kiểm soát phù hợp với loại chỉ tiêu

### 3.1. Một số ròng cần các số hỗ trợ để giải thích

Với số phát sinh có dấu, nên có ít nhất các cột sau:

| Cột | Định nghĩa trong bài | Phát hiện được gì? |
|---|---|---|
| `line_count` | Số dòng vật lý thuộc phạm vi sau lựa chọn hợp lệ | Thiếu/thừa dòng ở lớp đang đối chiếu |
| `distinct_key_count` | Số khóa fact nguồn duy nhất theo hợp đồng | Nhân dòng hoặc nhận lại không được xử lý đúng |
| `positive_amount` | Tổng các amount chuẩn hóa lớn hơn 0 | Biến động phần tăng bị che khi chỉ nhìn số ròng |
| `negative_abs_amount` | Tổng trị tuyệt đối của các amount nhỏ hơn 0 | Thiếu chứng từ giảm/đảo hoặc đảo dấu sai |
| `net_amount` | Tổng có dấu; bằng positive trừ negative_abs | Kết quả chính của số phát sinh |
| `exception_count` | Số trường hợp không đủ điều kiện chốt | Cho biết số tổng chưa đủ bằng chứng để công bố |

Các tên “tổng dương” và “tổng âm tuyệt đối” ở đây **không có nghĩa** thay thế cột Nợ/Có kế toán. Với số doanh thu đã chuẩn hóa dương khi tăng, một dòng credit memo âm không thể được gọi tùy tiện là Nợ chỉ dựa trên dấu hiển thị. Nếu kiểm soát hạch toán, hãy giữ riêng debit/credit indicator và hợp đồng chuẩn hóa dấu kế toán.

Ngoài ra có thể lưu số chứng từ, số tài khoản hoặc số nhóm khách hàng, nhưng cần ghi cách đếm DISTINCT và khóa đầy đủ. Số bản tin giao nhận, số dòng nguồn và số chứng từ là ba phép đếm khác nhau.

### 3.2. Phát sinh không phải số dư

- **Phát sinh kỳ:** cộng các dòng thuộc khoảng/kỳ đã chọn theo điều kiện nghiệp vụ.
- **Số dư cuối kỳ:** cần số dư đầu kỳ và các biến động theo hợp đồng số dư.
- **Ảnh chụp tại ngày:** cần một mốc snapshot; thông thường không cộng các ảnh chụp tháng để tạo số dư cả năm.

Ví dụ tài khoản phải thu có đầu tháng 300, phát sinh tăng 120 và giảm 80 triệu VND. Số phát sinh ròng là 40, số dư cuối tháng là 340. Đối chiếu đích 40 với nguồn 340 là sai loại số đo, không phải sai số làm tròn 300.

Các API số dư G/L của SAP phân biệt số đầu kỳ, biến động và cuối kỳ. Khi dùng chúng, hãy đọc đúng định nghĩa và điều kiện của dịch vụ được chọn, xem [SAP Help — APIs for General Ledger Accounting](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0fa84c9d9c634132b7c4abb9ffdd8f06/54eaa306f7014d179cc540aab92faa92.html). Không áp dụng công thức chuyển số dư sang mọi tài khoản hay mọi sản phẩm SAP mà chưa xác minh.

### 3.3. Số 0, không có hoạt động và chưa có dữ liệu

Ba trường hợp có thể cùng hiển thị một ô trống nhưng phải được phân biệt:

| Tình huống | Bằng chứng | Cách ghi trạng thái |
|---|---|---|
| Hai dòng +100 và −100 | Có hai khóa, tổng bằng 0 | `COMPLETE`, net=0, count=2 |
| Nguồn được xác nhận đầy đủ nhưng không có dòng hợp lệ | Manifest có công ty–kỳ; phạm vi đã hoàn tất | `NO_ACTIVITY`, count=0, net=0 theo quy ước đã chốt |
| Lượt nạp công ty đó chưa hoàn tất | Không có xác nhận đủ phạm vi | `INCOMPLETE`, amount chưa xác nhận; không giả thành 0 |

Cần một **danh sách phạm vi mong đợi** hoặc manifest được duyệt. Nếu chỉ group dữ liệu đã đến, một công ty mất toàn bộ dòng sẽ biến mất khỏi bảng và không có cơ hội báo lỗi.

## 4. Tạo bằng chứng từ nguồn đến báo cáo

### 4.1. Hai bảng phải được tính độc lập

Không lấy bảng số kiểm soát nguồn rồi tải chính nó vào đích làm “kết quả kiểm soát đích”. Cách đó chỉ chứng minh đã chuyển được một bảng tổng, không chứng minh fact đích đúng.

Quy trình có thể triển khai như sau:

```mermaid
flowchart TD
    A["Chốt chỉ tiêu và manifest công ty–kỳ"] --> B["Chốt nguồn, cutoff và phạm vi quyền"]
    B --> C["Đọc khóa và amount hợp lệ từ nguồn"]
    C --> D["Tính số kiểm soát nguồn độc lập"]
    C --> E["Luồng CDS, nạp và mô hình đích"]
    E --> F["Tính số kiểm soát fact đích"]
    D --> G["Ghép theo đầy đủ khóa kiểm soát"]
    F --> G
    G --> H{"Đủ ô và khớp các điều kiện?"}
    H -->|"Không"| I["Truy khóa thiếu, thừa, sai chiều hoặc sai dấu"]
    I --> J["Sửa nguyên nhân và kiểm lại phạm vi"]
    J --> F
    H -->|"Có"| K["Kiểm báo cáo và tài khoản đại diện"]
    K --> L["Chấp nhận có bằng chứng và công bố"]
```

“Độc lập” ở đây là độc lập về phép tính và đường bằng chứng. Nguồn kiểm soát có thể do người nghiệp vụ có quyền lấy từ ứng dụng chuẩn, hoặc một truy vấn nguồn được duyệt. Cần lưu điều kiện lựa chọn, không chỉ ảnh chụp số cuối.

### 4.2. Kiểm soát ở nhiều lớp, nhưng không trộn cấp chi tiết

| Lớp | Đối tượng tính lại | Điều kiện so được |
|---|---|---|
| Nguồn SAP | Dòng chứng từ theo hợp đồng và cutoff | Tập tài khoản/trạng thái, lịch, tiền, quyền đã xác nhận |
| Tầng nhận dữ liệu | Khóa nguồn hiện hành hoặc sự kiện theo mô hình | Phân biệt bảng sự kiện với bảng trạng thái đã khử bản giao lặp |
| Fact được công bố | Dòng chuẩn hóa hợp lệ | Không mất/nhân dòng do join; ánh xạ công ty và dấu đúng |
| Mô hình phục vụ phân tích | Measure và chiều cùng phạm vi | Bộ lọc, aggregation, hierarchy, currency conversion rõ |
| SAC hoặc ứng dụng tiêu thụ | Ô hiển thị dưới người dùng thử | Cùng đơn vị, bộ lọc và quyền; tính cả export nếu thuộc phạm vi |

Với CDS, cần chọn đối tượng và cách truy xuất được hỗ trợ ở edition/release thật. Một view dùng cho phân tích không tự chứng minh có thể trích xuất hay hỗ trợ delta. Với BW/4HANA, phải cố định phiên bản dữ liệu và ngữ cảnh query cần so. Với Datasphere, kiểm tra nguồn, mô hình và quyền tại lớp áp dụng. Bài này mô tả hợp đồng kiểm soát, không cấp sẵn một pipeline dùng được trên mọi hệ thống.

### 4.3. Chênh lệch tiền và chênh lệch cấu trúc là hai cổng riêng

```text
amount_delta = target_net - source_net
key_delta    = target_distinct_keys - source_distinct_keys
```

`amount_delta=0` và `key_delta=0` vẫn chưa đủ chứng minh hai tập khóa giống nhau: đích có thể mất một khóa và thừa một khóa khác cùng số tiền. Khi cần bảo đảm truy vết, phải đối chiếu tập khóa hoặc drill xuống các dòng khác biệt theo hợp đồng.

Với case số nguyên triệu VND của bài, điều kiện số tiền là bằng chính xác. Trong hệ thống thật, ngưỡng chênh lệch phải được người có trách nhiệm phê duyệt theo đơn vị, độ chính xác và quy tắc làm tròn. Không đặt một tỷ lệ chung 1% rồi bỏ qua thiếu chứng từ nhỏ.

## 5. Sản phẩm mẫu: bảng kiểm soát doanh thu hai công ty, hai kỳ

### 5.1. Phạm vi đã chốt

Đây là dữ liệu giả lập phục vụ học tập; mã và thời điểm không xác nhận một tenant SAP thật. Hợp đồng `REV-POSTED-v1` quy định:

- Một nguồn logic `ERP-P`, client `100`, ledger minh họa `0L`.
- Công ty `A1000` và `B2000` cùng lịch năm dương lịch trong tình huống; fiscal year=2026, period=011 hoặc 012.
- Lấy các dòng doanh thu đã hạch toán trong phạm vi; tăng doanh thu chuẩn hóa dương, giảm/đảo âm; không lấy thuế hoặc dòng phải thu vào cùng measure.
- Amount trong company code currency VND; bảng dưới hiển thị theo **triệu VND**. Không quy đổi tiền tệ và không thực hiện bút toán loại trừ hợp nhất.
- Mỗi `line_key` là một khóa nguồn duy nhất đã bao gồm ngữ cảnh hệ thống, client, ledger, công ty, năm, chứng từ và dòng. Nhãn ngắn trong bảng chỉ giúp theo dõi.
- Run `CTL-R1` đã xác nhận đủ dữ liệu ở cả nguồn và fact đích tới cutoff của bản R1. Chỉ kiểm tra sau khi có bằng chứng hoàn tất phạm vi.

### 5.2. Tập nguồn và bảng số kỳ vọng

| Nhãn khóa dòng | Công ty | Kỳ | Amount chuẩn hóa | Ý nghĩa giả lập |
|---|---|---|---:|---|
| L01 | A1000 | 011 | +100 | Ghi nhận doanh thu |
| L02 | A1000 | 011 | +50 | Ghi nhận doanh thu khác |
| L03 | A1000 | 011 | −20 | Điều chỉnh giảm |
| L04 | B2000 | 011 | +80 | Ghi nhận doanh thu |
| L05 | B2000 | 011 | −10 | Điều chỉnh giảm |
| L06 | A1000 | 012 | −100 | Đảo khoản gốc L01 ở kỳ sau |
| L07 | A1000 | 012 | +90 | Ghi nhận thay thế |
| L08 | B2000 | 012 | +40 | Ghi nhận doanh thu |
| L09 | B2000 | 012 | +20 | Ghi nhận doanh thu khác |

Kết quả nguồn đã tính độc lập:

| Công ty | Năm/kỳ | Dòng | Khóa duy nhất | Tổng dương | Tổng âm tuyệt đối | Số ròng |
|---|---|---:|---:|---:|---:|---:|
| A1000 | 2026/011 | 3 | 3 | 150 | 20 | 130 |
| B2000 | 2026/011 | 2 | 2 | 80 | 10 | 70 |
| A1000 | 2026/012 | 2 | 2 | 90 | 100 | −10 |
| B2000 | 2026/012 | 2 | 2 | 60 | 0 | 60 |
| **Toàn phạm vi** | **Hai kỳ** | **9** | **9** | **380** | **130** | **250** |

Các phép kiểm chéo đều có lý do:

```text
Kỳ 011: 130 + 70 = 200
Kỳ 012: -10 + 60 = 50
A1000 hai kỳ: 130 - 10 = 120
B2000 hai kỳ: 70 + 60 = 130
Toàn phạm vi: 200 + 50 = 120 + 130 = 380 - 130 = 250
```

Ở case này, cùng tiền tệ và cùng định nghĩa phát sinh cho phép cộng hai kỳ. Không chuyển kết luận ấy thành “mọi chỉ tiêu theo kỳ đều cộng được”. Hai dòng L01 và L06 vẫn nằm trong hai kỳ khác nhau; không xóa cả cặp để viết lại lịch sử tháng 11.

### 5.3. Một bảng đích có tổng đúng nhưng vẫn thất bại

Xét **một lỗi độc lập**: pipeline ánh xạ sai công ty của L05 từ B2000 sang A1000; các trường khác và số tiền giữ nguyên. Khi đó:

| Công ty/kỳ | Nguồn ròng | Đích ròng | Delta (đích − nguồn) | Số dòng nguồn/đích | Kết luận |
|---|---:|---:|---:|---|---|
| A1000/011 | 130 | 120 | −10 | 3/4 | Sai phân bổ công ty |
| B2000/011 | 70 | 80 | +10 | 2/1 | Sai phân bổ công ty |
| A1000/012 | −10 | −10 | 0 | 2/2 | Khớp trong ô này |
| B2000/012 | 60 | 60 | 0 | 2/2 | Khớp trong ô này |
| **Toàn phạm vi** | **250** | **250** | **0** | **9/9** | **Không đạt** |

Ngay cả tổng kỳ 011 cũng vẫn là 200. Cần drill theo khóa L05: nguồn của khóa đầy đủ thuộc B2000, đích đã đưa vào A1000. Không sửa bảng kiểm soát nguồn thành 120/80 để “khớp” pipeline.

Mất một dòng và thừa một dòng cùng giá trị còn có thể khiến cả count lẫn tổng trong một ô bằng nhau. Vì vậy báo cáo nghiệm thu cần kèm kết quả đối chiếu khóa hoặc lý do chấp nhận rủi ro đã được phê duyệt, không chỉ hai cột delta bằng 0.

### 5.4. Bảng nghiệm thu sau sửa

Sau khi sửa ánh xạ và chạy lại phạm vi được xác nhận, sản phẩm bàn giao gồm:

| Thành phần | Giá trị hoặc bằng chứng kỳ vọng |
|---|---|
| Hồ sơ lựa chọn | `CTL-R1`, `REV-POSTED-v1`, ERP-P/client 100, ledger 0L, VND, company A1000/B2000, FY2026/011–012 |
| Phạm vi mong đợi | Bốn ô công ty–kỳ có đủ trạng thái hoàn tất |
| Đối chiếu số | Đích trở về 130/70/−10/60; cả bốn delta tiền bằng 0 |
| Đối chiếu dòng | 3/2/2/2; tổng 9 dòng và 9 khóa duy nhất |
| Đối chiếu dấu | Tổng dương 380, âm tuyệt đối 130, ròng 250 |
| Bằng chứng khóa | L01–L09 đúng một lần ở tập fact hiện hành, đúng company–period; không mất L06 |
| Nhận lại dữ liệu | Nạp lại cùng phạm vi và cùng dữ liệu nguồn vẫn 9 khóa, ròng 250 |
| Quyền U-A | Chỉ thấy A1000: kỳ 011=130, kỳ 012=−10, tổng được phép 120 |
| Quyền U-B | Chỉ thấy B2000: kỳ 011=70, kỳ 012=60, tổng được phép 130 |
| Quyền U-AB | Thấy cả bốn ô và tổng 250 theo nhiệm vụ được cấp |
| Quyền U-0 | Không có dữ liệu chi tiết hoặc tổng số tiền ngoài quyền; hành vi báo từ chối/không dữ liệu theo thiết kế |
| Chấp nhận | Người phụ trách định nghĩa chỉ tiêu xác nhận số nguồn; người phụ trách dữ liệu xác nhận nạp/khóa; chủ báo cáo xác nhận ứng dụng và quyền |

Các tên U-A/U-B là **tài khoản thử giả định**, không phải role chuẩn của SAP. Kiểm thử bằng tài khoản đại diện thực, không dùng admin làm bằng chứng cho người dùng hạn chế. Cơ chế security phụ thuộc model và loại kết nối; bộ lọc giao diện không thay thế kiểm soát truy cập ở lớp thích hợp.

### 5.5. Ba quyết định thiết kế quan trọng

1. **Giữ bốn ô thay vì chỉ một tổng 250.** Điều này làm lộ việc chuyển −10 giữa công ty mà grand total không phản ánh. Cổng nghiệm thu xét mọi ô chứ không chỉ trạng thái “tổng khớp”.
2. **Lưu tổng dương, tổng âm và dấu vết khóa.** Một cặp tăng/giảm có thể triệt tiêu; mất chứng từ đảo L06 không được che bằng một sửa tay ở mô hình. Các số phụ giúp khoanh vùng nhưng không thay thế bộ khóa.
3. **Tách số liệu, độ đầy đủ và quyền.** Ô chưa nhận đủ không được biểu diễn là 0; số đối chiếu toàn phạm vi cũng không được lộ qua total/export cho U-A hoặc U-0. Kết quả “đúng dưới tài khoản admin” chỉ là một bằng chứng kỹ thuật hẹp.

### 5.6. Ba nhánh ngoại lệ không cộng dồn

Mỗi nhánh dưới đây bắt đầu lại từ tập đúng L01–L09, không áp dụng nối tiếp nhau:

| Nhánh | Kết quả phát hiện | Cách xử lý và kiểm lại |
|---|---|---|
| Thiếu L06=−100 ở đích | A1000/012 thành 90 thay vì −10; đích 8 dòng, tổng 350 | Truy phạm vi/bộ lọc nhận đảo; khôi phục đúng dòng nguồn; kiểm 9 khóa và 250 |
| L07=+90 bị ghi thêm một lần | A1000/012 thành 80; đích 10 dòng nhưng 9 khóa, tổng 340 | Chẩn đoán cơ chế nhận lại hoặc join, không dùng DISTINCT amount; kiểm mỗi khóa đúng một trạng thái hợp lệ |
| Sau R1 có thêm L10=−5 thuộc A1000/011 | Nguồn bản mới A1000/011=125; tổng 245 và 10 khóa | Chốt lại mốc R2; hoàn tất nạp R2, đối chiếu R2 với R2; giữ R1 để giải thích vì sao bản trước là 250 |

Không kết luận target thiếu 5 nếu đem source mới 245 so với bản đích R1=250 mà chưa xác nhận nạp R2. Ngược lại, khi nguồn và đích đã cùng hoàn tất R2 mà đích vẫn 250, đó mới là chênh lệch cần điều tra theo đúng phạm vi.

## 6. Đối chiếu không làm biến mất ô lỗi

### 6.1. Mẫu logic tổng hợp và ghép

SQL sau là **mẫu giải thích thuật toán** trên các bảng logic giả định, không phải SQL có thể chạy ngay trên một CDS/API SAP. Khóa và bộ lọc phải được ánh xạ sang cấu trúc thật đã được cấp quyền. Các amount ở đây đã được chuẩn hóa và cùng một mã tiền tệ trong mỗi nhóm.

Đầu vào còn phải được kiểm tra khóa bắt buộc, company, kỳ, mã tiền và amount không bị thiếu; dòng sai đi vào tập ngoại lệ có số đếm riêng. Không để SUM âm thầm bỏ qua amount NULL rồi ghi kết quả là đầy đủ. Mẫu SQL chỉ minh họa các dòng đã hợp lệ; một run còn ngoại lệ chặn công bố vẫn không được chấp nhận dù các ô số khớp.

```sql
WITH source_control AS (
    SELECT company_code, fiscal_year, fiscal_period, currency_code,
           COUNT(*) AS rows_n,
           COUNT(DISTINCT source_line_key) AS keys_n,
           SUM(CASE WHEN amount > 0 THEN amount ELSE 0 END) AS pos,
           SUM(CASE WHEN amount < 0 THEN -amount ELSE 0 END) AS neg_abs,
           SUM(amount) AS net
    FROM approved_source_scope
    GROUP BY company_code, fiscal_year, fiscal_period, currency_code
),
target_control AS (
    SELECT company_code, fiscal_year, fiscal_period, currency_code,
           COUNT(*) AS rows_n,
           COUNT(DISTINCT source_line_key) AS keys_n,
           SUM(CASE WHEN amount > 0 THEN amount ELSE 0 END) AS pos,
           SUM(CASE WHEN amount < 0 THEN -amount ELSE 0 END) AS neg_abs,
           SUM(amount) AS net
    FROM approved_target_scope
    GROUP BY company_code, fiscal_year, fiscal_period, currency_code
)
SELECT COALESCE(s.company_code, t.company_code) AS company_code,
       COALESCE(s.fiscal_year, t.fiscal_year) AS fiscal_year,
       COALESCE(s.fiscal_period, t.fiscal_period) AS fiscal_period,
       COALESCE(s.currency_code, t.currency_code) AS currency_code,
       s.rows_n AS source_rows, t.rows_n AS target_rows,
       s.keys_n AS source_keys, t.keys_n AS target_keys,
       s.net AS source_net, t.net AS target_net,
       CASE WHEN s.company_code IS NULL THEN 'EXTRA_TARGET_CELL'
            WHEN t.company_code IS NULL THEN 'MISSING_TARGET_CELL'
            WHEN s.rows_n <> t.rows_n OR s.keys_n <> t.keys_n
              OR s.pos <> t.pos OR s.neg_abs <> t.neg_abs OR s.net <> t.net
              THEN 'DIFFERENCE'
            ELSE 'NUMERIC_MATCH' END AS comparison_status
FROM source_control s
FULL OUTER JOIN target_control t
  ON s.company_code = t.company_code
 AND s.fiscal_year = t.fiscal_year
 AND s.fiscal_period = t.fiscal_period
 AND s.currency_code = t.currency_code;
```

Ví dụ cố ý đặt nguồn/đích vào hai scope đã xác nhận chung source, client, ledger, variant, rule và cutoff nên không lặp các cột đó. Trong triển khai nhiều phạm vi, phải đưa chúng vào khóa/group/join hoặc ràng buộc bằng manifest; không bỏ vì mẫu trên ít cột.

`FULL OUTER JOIN` giữ ô chỉ có ở một phía. Còn ô không có dòng ở cả hai phía chỉ được phát hiện khi đối chiếu thêm **manifest bốn ô mong đợi** và trạng thái nạp. Nếu engine/công cụ không có cách ghép này, có thể tạo hai tập thiếu–thừa và hợp nhất kết quả tương đương, miễn không bỏ sót trường hợp nào.

Không dùng `COALESCE(target_net, 0)` trước khi phân loại độ đầy đủ. `NUMERIC_MATCH` là kết quả của các điều kiện số trong mẫu, **không phải** nhãn hoàn tất toàn bộ nghiệm thu: còn kiểm tập khóa, ngoại lệ, quyền và chấp nhận.

### 6.2. Hồ sơ chênh lệch phải dẫn đến hành động

| Trường | Ví dụ điền cho lỗi L05 |
|---|---|
| Mã sai lệch | `CTL-R1-D01` |
| Ô nguồn | B2000/2026/011/VND/REV-POSTED-v1 |
| Triệu chứng | B tăng 10; A giảm 10; toàn phạm vi không đổi |
| Bằng chứng | Khóa L05 ở nguồn thuộc B2000, đích được gán A1000 |
| Lớp nghi ngờ | Ánh xạ tổ chức trước fact được công bố |
| Người xử lý | Nhóm mô hình dữ liệu; nghiệp vụ xác nhận mapping đúng |
| Cổng công bố | Chưa chấp nhận toàn phạm vi; không bỏ ô B khỏi báo cáo để vượt gate |
| Kiểm tra lại | Bốn ô đúng 130/70/−10/60, 9 khóa, bảng quyền và replay đều đạt |

Một ô “đã giải thích” không tự động được xem là “đã sửa”. Nếu quyết định công bố có điều kiện là phù hợp, phải ghi phạm vi ảnh hưởng, người chấp nhận, cảnh báo người dùng và điều kiện kết thúc ngoại lệ.

## 7. Lỗi thường gặp và cách sửa

| Sai/cách nhận biết | Hệ quả | Cách sửa cụ thể |
|---|---|---|
| Chỉ so grand total 250 | L05 chuyển công ty vẫn qua kiểm tra | So từng ô công ty–kỳ và khóa nguồn; đừng chỉ thêm một hàng tổng |
| Inner join hai bảng kiểm soát | Ô đích mất hẳn không xuất hiện trong bảng sai lệch | Giữ ô chỉ có một phía và đối chiếu manifest, không chỉ join phần giao |
| Trộn VND và USD vì cùng vai trò tiền tệ | Số tổng vô nghĩa dù phép SUM chạy được | Giữ currency code trong khóa; chỉ tổng hợp sau quy đổi theo hợp đồng được duyệt |
| Lọc bỏ mọi chứng từ bị đảo | Mất phát sinh lịch sử hoặc mất một phía của cặp | Chốt số đo theo kỳ; giữ các dòng posted hợp lệ và dấu của từng kỳ theo quy tắc |
| Cộng các số dư cuối tháng | Tạo tổng không có nghĩa về số dư | Chọn cuối kỳ hoặc logic biến động; kiểm opening/movement/closing riêng |
| Lấy nguồn mới đối chiếu đích bản cũ | Gắn nhãn mất dữ liệu cho tình huống chưa nạp tới mốc | Cố định cutoff/run; so cùng phiên bản hoặc lập cầu thay đổi có giải thích |
| Đổi null thành 0 trước kiểm tra | Công ty chưa nạp bị hiểu là không có hoạt động | Phân loại COMPLETE/NO_ACTIVITY/INCOMPLETE rồi mới trình bày số |
| Dùng tài khoản admin cho mọi ca thử | Có thể lộ tổng công ty khác qua report hoặc export | Kiểm U-A/U-B/U-AB/U-0, cả số tổng và đường drill/export trong scope |
| Dùng DISTINCT amount để chữa nhân dòng | Hai chứng từ hợp lệ cùng giá trị bị xóa một | Kiểm khóa fact và cardinality; tổng trên bản ghi đúng, không khử theo số tiền |

## 8. Bài thực hành

### Bài 1. Tổng đúng nhưng sai công ty

Nguồn có A/011: `+70, +30, −10`; B/011: `+60, −20`. Đích chuyển dòng `−20` của B sang A, còn lại không thay đổi. Cùng tiền tệ, cùng quy tắc và cutoff, mỗi dòng có khóa khác nhau.

Hãy lập nguồn/đích theo công ty với số dòng, số ròng, delta và kết luận cho tổng toàn phạm vi. Chỉ ra khóa cần điều tra; không được sửa nguồn để khớp đích.

### Bài 2. Phân biệt số 0 với chưa đủ dữ liệu

Manifest có C/012, D/012 và E/012. Nguồn C có hai dòng `+100, −100`, đích có đủ hai khóa. D được nguồn và luồng đích xác nhận đã hoàn tất nhưng không có hoạt động hợp lệ. Nguồn E có `+50`, còn lượt nạp E đang lỗi, chưa xác nhận đủ phạm vi; bảng fact đích chưa có dòng E.

Lập ba dòng kết quả gồm count, amount được phép công bố, trạng thái độ đầy đủ và kết luận đối chiếu. Giải thích vì sao không thể cho cả ba net=0 rồi ghi PASS.

### Bài 3. Cùng tên “tháng 12” nhưng khác số đo và tiền tệ

Nguồn chỉ tiêu X là số dư phải thu đầu tháng 300, tăng 120, giảm 80 triệu VND. Đích đang hiển thị SUM phát sinh có dấu là 40. Ngoài ra, bảng nguồn có công ty P với 100 triệu VND và công ty Q với 10 nghìn USD, chưa có quy tắc quy đổi được duyệt.

Viết hợp đồng kiểm soát tối thiểu cho X và tính số dư cuối tháng kỳ vọng. Sau đó quyết định có thể tạo một grand total cho P+Q hay không; nêu đầu vào còn thiếu nếu muốn có tổng chung. Hai phần dữ kiện độc lập, không cộng P/Q vào số dư X.

### Bài 4. Điều chỉnh muộn và nhận lại

R1 đã chấp nhận A/011=130, B/011=70, A/012=−10, B/012=60; 9 khóa, tổng 250. Sau cutoff, nguồn ghi thêm L10=−5 vào A/011. Nguồn R2 xác nhận đủ 10 khóa; đích R2 đã nhận L10 nhưng ghi thêm L07=+90 một lần thứ hai. Không có thay đổi khác; đơn vị triệu VND.

Tính bảng kiểm soát R2 đúng và bảng đích đang sai, số dòng vật lý/khóa duy nhất, grand total và delta. Viết quyết định công bố, hai bằng chứng để chấp nhận sau sửa và một ca thử quyền cho U-A. Giữ R1 nguyên trạng.

## 9. Câu hỏi tự kiểm tra

1. Vì sao hai bảng cùng có 9 dòng, 9 khóa và tổng 250 vẫn có thể khác dữ liệu?
2. Tại sao fiscal year variant và currency code cần được cố định dù giao diện chỉ hiển thị company–period?
3. Khi nào một ô không có dòng được phép hiển thị 0, và khi nào không?
4. FULL OUTER JOIN có tự phát hiện một công ty–kỳ không có dòng ở cả nguồn lẫn đích không?
5. Vì sao một bảng kiểm soát nguồn có quyền toàn bộ công ty không nên được đưa nguyên cho mọi người dùng SAC?

## 10. Đáp án gợi ý

<details>
<summary>Đối chiếu Bài thực hành</summary>

**Bài 1.** Với `delta = đích − nguồn`, bảng kiểm soát là:

| Công ty/kỳ | Dòng nguồn | Dòng đích | Ròng nguồn | Ròng đích | Delta | Kết luận |
|---|---:|---:|---:|---:|---:|---|
| A/011 | 3 | 4 | 90 | 70 | −20 | Không đạt: nhận thêm dòng giảm của B |
| B/011 | 2 | 1 | 40 | 60 | +20 | Không đạt: mất dòng giảm thuộc B |
| **Toàn phạm vi** | **5** | **5** | **130** | **130** | **0** | **Không đạt dù tổng khớp** |

A nguồn là `70+30−10=90`; B nguồn là `60−20=40`. Điều tra khóa đầy đủ của dòng −20 thuộc B, so nguồn–mapping–fact. Không sửa nguồn hoặc chỉ sửa ô tổng để che sai phân bổ; tổng đúng không chấp nhận được việc đổi chủ thể công ty.

**Bài 2.**

| Ô | Nguồn/đích | Amount và trạng thái hợp lệ | Kết luận |
|---|---|---|---|
| C/012 | 2/2 dòng, hai khóa đối chiếu khớp | Net 0; COMPLETE | Khớp trong phạm vi đã xác nhận; có phát sinh triệt tiêu |
| D/012 | 0/0 dòng, manifest đủ và xác nhận không hoạt động | Net 0 theo quy ước; NO_ACTIVITY | Khớp không hoạt động; có bằng chứng khác ô trống do lỗi |
| E/012 | Nguồn 1 dòng, +50; đích chưa đủ | Nguồn 50; đích chưa xác nhận, INCOMPLETE | Không PASS; xử lý nạp rồi kiểm khóa/amount/cutoff |

Ghi đích E=0 làm người đọc hiểu sai rằng đã xác nhận không có hoạt động hoặc mất đúng 50 ở một tập đầy đủ. Biết E còn lỗi có ích hơn một con số giả chắc chắn.

**Bài 3.** X phải cố định loại chỉ tiêu “số dư cuối tháng”, tài khoản/phạm vi, ledger, lịch, kỳ, tiền tệ, dấu và cutoff. Opening 300, movement=`120−80=40`, closing 340 triệu VND. Đích 40 chỉ đúng nếu nó được định nghĩa là phát sinh ròng; muốn so với closing phải bổ sung logic/bằng chứng opening tương thích. P 100 triệu VND và Q 10 nghìn USD không tạo một grand total có nghĩa trước quy đổi. Cần đồng tiền báo cáo, nguồn/ngày/loại tỷ giá, cách làm tròn và xử lý tỷ giá thiếu, cùng quyền/phạm vi. Không chọn tỷ giá tùy ý để làm hai số khớp.

**Bài 4.** Mỗi ô dưới đây thuộc cùng cutoff R2; đơn vị là triệu VND. `Dòng/khóa` tách số dòng vật lý khỏi số khóa duy nhất:

| Công ty/kỳ | Dòng/khóa nguồn | Ròng nguồn R2 | Dòng/khóa đích | Ròng đích R2 sai | Delta |
|---|---|---:|---|---:|---:|
| A/011 | 4/4 | 125 | 4/4 | 125 | 0 |
| B/011 | 2/2 | 70 | 2/2 | 70 | 0 |
| A/012 | 2/2 | −10 | 3/2 | 80 | +90 |
| B/012 | 2/2 | 60 | 2/2 | 60 | 0 |
| **Toàn phạm vi** | **10/10** | **245** | **11/10** | **335** | **+90** |

L10 đưa A/011 từ 130 xuống 125. Đích ghi lặp L07 làm A/012 thành `−10+90=80`, nên sai lệch +90 không nằm ở ô nhận điều chỉnh muộn.

- **Quyết định công bố:** không công bố R2 là bản đã chấp nhận; lưu run và ô lỗi, sửa nguyên nhân ghi lặp, không khử theo amount.
- **Bằng chứng sau sửa thứ nhất:** đối chiếu nguồn và đích cùng cutoff R2, đủ mười khóa đúng một lần, đúng company–period; bốn ô là 125/70/−10/60 và tổng 245.
- **Bằng chứng sau sửa thứ hai:** replay cùng dữ liệu vẫn giữ mười dòng, mười khóa và tổng 245; lưu kết quả kiểm soát trước/sau replay để chứng minh không nhân dòng.
- **Ca thử U-A:** sau sửa, U-A chỉ thấy A/011=125 và A/012=−10, tổng được phép 115; không thấy tổng 245 hoặc các dòng B, kể cả export trong phạm vi thử. Phải so cả hai ô vì riêng tổng không chứng minh phân bổ đúng.
- **Dấu vết phiên bản:** giữ R1=250 theo mốc cũ; R2 liên kết R1 và giải thích chênh −5 bằng khóa L10. Không sửa lịch sử R1 thành 245.

</details>

<details>
<summary>Đối chiếu Câu hỏi tự kiểm tra</summary>

**Câu 1.** Hai tập có thể thay một khóa bằng một khóa khác cùng amount hoặc phân bổ cùng các dòng sang công ty/kỳ khác; count và tổng không mô tả danh tính cũng như thuộc tính của từng fact. Cần so các ô và tập khóa theo hợp đồng.

**Câu 2.** Cùng nhãn kỳ có thể thuộc khoảng ngày khác nhau, còn cùng vai trò tiền tệ có thể mang mã tiền khác nhau. Không giữ ngữ cảnh sẽ cho phép ghép hoặc cộng các số không tương thích ngay từ đầu.

**Câu 3.** Chỉ khi phạm vi mong đợi và độ đầy đủ được xác nhận, đồng thời có quy ước trình bày không hoạt động. Một nguồn/lượt nạp chưa hoàn tất phải giữ trạng thái chưa xác nhận thay vì giả số 0.

**Câu 4.** Không. Phép ghép chỉ thấy khóa đã có ít nhất ở một phía. Cần manifest hoặc lưới phạm vi mong đợi với trạng thái hoàn tất để phát hiện ô biến mất ở cả hai phía.

**Câu 5.** Bảng kiểm soát cũng chứa thông tin kinh doanh nhạy cảm. Người chỉ được công ty A không mặc nhiên được grand total toàn tập, và phép trừ total−A còn có thể làm lộ B. Phải áp dụng phạm vi quyền đúng lớp và thử với người dùng đại diện, không chỉ ẩn cột/gắn filter giao diện.

</details>

## 11. Checklist nghiệm thu bảng số kiểm soát

- [ ] Đã chốt chỉ tiêu phát sinh/số dư/snapshot và phiên bản công thức; không dùng chung nhãn cho các nghĩa khác nhau.
- [ ] Company code, nguồn/client, ledger, năm/kỳ/variant, tiền tệ và đơn vị đều khôi phục được từ hồ sơ của mỗi ô.
- [ ] Manifest bao phủ đầy đủ công ty–kỳ phải kiểm tra, kể cả nơi không có dòng.
- [ ] Đã xác nhận nguồn và từng lớp đích cùng cutoff hoặc có cầu thay đổi được duyệt.
- [ ] Số nguồn và đích được tính độc lập trên các tập phù hợp, không dùng cùng một bảng tổng để tự đối chiếu.
- [ ] Đã kiểm tổng dương, âm tuyệt đối, số ròng, số dòng và khóa duy nhất theo đúng công thức.
- [ ] Giữ ô chỉ có một phía; không inner join làm biến mất phạm vi thiếu.
- [ ] Đã truy và giải quyết các khóa thiếu/thừa/sai company–period hoặc ghi rõ ngoại lệ chưa chấp nhận.
- [ ] Đã thử chứng từ đảo khác kỳ, điều chỉnh đến muộn và replay, không xóa lịch sử để ép số khớp.
- [ ] Đã phân biệt COMPLETE/NO_ACTIVITY/INCOMPLETE; không thay dữ liệu chưa biết bằng 0.
- [ ] U-A, U-B, U-AB, U-0 cho đúng số được phép và không lộ tổng/drill/export ngoài quyền trong phạm vi nghiệm thu.
- [ ] Có người xác nhận số nguồn, cách nạp và báo cáo; lưu bản gốc/bản điều chỉnh cùng bằng chứng và quyết định công bố.

## 12. Ghi nhớ

Một bảng kiểm soát tốt không chỉ chứng minh phép cộng đúng. Nó giải thích **số nào, của công ty nào, theo kỳ và quy tắc nào, tới mốc nào, ai được thấy và dòng nguồn nào chứng minh điều đó**. Bắt đầu từ các ô có nghĩa và phạm vi đầy đủ, sau đó mới tổng hợp lên mức rộng hơn.

## 13. Tài liệu tham khảo

Các nguồn dưới đây là tài liệu SAP chính thức để kiểm tra đúng khả năng và ngữ nghĩa ở sản phẩm/phiên bản liên quan. Bộ số liệu, logic SQL và mã kiểm soát trong bài là ví dụ tự dựng; không phải tài liệu triển khai đã chạy trên một hệ thống cụ thể.

1. [SAP S/4HANA Cloud Public Edition — Trial Balance](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0fa84c9d9c634132b7c4abb9ffdd8f06/5fd7a355a1d07b43e10000000a4450e5.html): tra phạm vi trình bày số dư theo ledger, công ty, kỳ trước khi chọn báo cáo đối chiếu; chọn đúng release của hệ thống.
2. [SAP S/4HANA Cloud — APIs for General Ledger Accounting](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0fa84c9d9c634132b7c4abb9ffdd8f06/54eaa306f7014d179cc540aab92faa92.html): tra phân biệt opening, moving và ending balances và dịch vụ G/L liên quan; không thay thế kiểm tra contract của endpoint cụ thể.
3. [SAP Datasphere — Define Measures](https://help.sap.com/docs/SAP_DATASPHERE/5a2cf6cf78ee4f03bbd49714d79d8559/903acb8d378d4984af8ad4f694d56529.html): tra số đo, tiền tệ/đơn vị và tổng hợp; dùng để rà cấu hình model phục vụ bảng kiểm soát.
4. [SAP Datasphere Business Content — Currency Conversion](https://help.sap.com/docs/SAP_DATASPHERE/6eb1eff34e4c4b1f90adfbfba1334240/a8752ecf6bfc1014a79e69594ccc91ad.html): xem ví dụ business content phân biệt tiền giao dịch/tiền công ty và tránh cộng các đồng tiền khác nhau; chi tiết áp dụng tùy content và cách kết nối, không là quy tắc chuyển đổi chung cho mọi pipeline.
5. [SAP Analytics Cloud — Set Up Data Access Control](https://help.sap.com/docs/SAP_ANALYTICS_CLOUD/18850a0e13944f53aa8a8b7c094ea29e/b46f2f74aea04c399ccb5c9b1bcc225e.html?locale=en-US): tra kiểm soát quyền dữ liệu trong model, phân biệt quyền thành viên với quyền vai trò; không dùng tài khoản quyền toàn bộ để kết luận người dùng hạn chế đã an toàn.
6. [SAP S/4HANA Cloud — Fiscal Year and Fiscal Year Variant](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0fa84c9d9c634132b7c4abb9ffdd8f06/7353d7531a4d424de10000000a174cb4.html): tra quan hệ ngày hạch toán, kỳ, năm tài chính và giới hạn cấu hình; tránh giả định có thể tùy ý dùng các lịch khác nhau trong cùng hệ thống.
