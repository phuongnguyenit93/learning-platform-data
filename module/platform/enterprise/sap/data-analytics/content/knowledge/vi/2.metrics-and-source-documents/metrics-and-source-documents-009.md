# Chốt chiều công ty, tổ chức bán hàng và trung tâm lợi nhuận

> Một dòng doanh thu có thể đồng thời thuộc một mã công ty, một tổ chức bán hàng và một trung tâm lợi nhuận, nhưng ba chiều này trả lời ba câu hỏi khác nhau. Chốt nguồn, khóa, thời điểm và phạm vi quyền của từng chiều trước khi đưa chúng lên báo cáo; tổng doanh thu không được thay đổi chỉ vì bổ sung tên hoặc nhóm tổ chức.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt góc nhìn sổ sách theo mã công ty, trách nhiệm thương mại theo tổ chức bán hàng và trách nhiệm quản trị theo trung tâm lợi nhuận.
- Lập hợp đồng cho từng chiều, gồm nguồn giá trị, khóa có ngữ cảnh, thuộc tính hiển thị và quy tắc thiếu dữ liệu.
- Kiểm tra phép ghép danh mục và bảng phân công không nhân dòng hoặc loại mất chứng từ.
- Chọn rõ cách trình bày theo cơ cấu tại ngày nghiệp vụ hay theo cơ cấu hiện hành, đồng thời giữ nguyên bằng chứng số liệu gốc.
- Viết ca nghiệm thu cho tổng, phân bổ, thay đổi cơ cấu và quyền trên tổ hợp nhiều chiều.

## 1. Ba chiều, ba câu hỏi và một tập chứng từ

Trong một cuộc họp yêu cầu, câu “xem doanh thu theo công ty và đơn vị kinh doanh” chưa đủ để dựng mô hình. Đơn vị kinh doanh có thể là tổ chức bán hàng, profit center, một nhóm profit center hoặc một phân loại quản trị riêng. Hai bảng dùng cùng nhãn “Miền Bắc” chưa chắc nói về cùng tập giao dịch.

| Chiều | Câu hỏi điển hình | Điều không được suy ra chỉ từ chiều này |
|---|---|---|
| Mã công ty, `CompanyCode` | Giá trị được ghi trong đơn vị sổ sách nào? | Không tự chứng minh đã hợp nhất hay loại trừ giao dịch nội bộ |
| Tổ chức bán hàng, `SalesOrganization` | Đơn vị thương mại nào chịu trách nhiệm cho giao dịch bán hàng? | Không tự xác định người hưởng lợi nhuận hoặc mọi bên kế toán trong luồng liên công ty |
| Trung tâm lợi nhuận, `ProfitCenter` | Giá trị được phân cho phạm vi trách nhiệm quản trị nào? | Không đồng nghĩa công ty pháp lý, tổ chức bán hàng hay số lợi nhuận hoàn chỉnh |

Trong bài, “công ty 1000” là cách gọi ngắn của **mã công ty 1000**, không phải lời khẳng định về pháp nhân của một doanh nghiệp thật. SAP có các đối tượng và cấu hình khác liên quan đến company, company code, controlling area và hợp nhất. Khi yêu cầu cần pháp nhân hoặc tập đoàn, phải bổ sung ánh xạ đã được bên nghiệp vụ xác nhận thay vì đổi nhãn của `CompanyCode`.

Một báo cáo “doanh thu theo profit center” vẫn chỉ có chỉ tiêu doanh thu. Muốn kết luận lợi nhuận phải chốt thêm chi phí, phân bổ, tài khoản, kỳ và cách tính tương ứng.

### 1.1. Quan hệ tổ chức không thay thế chứng từ phát sinh

Theo cấu trúc SAP S/4HANA được tài liệu SAP mô tả, một tổ chức bán hàng được gán cho một mã công ty; một mã công ty có thể có nhiều tổ chức bán hàng. Quan hệ cấu hình này giúp kiểm tra ngữ cảnh, nhưng không phải một phép tính để điền mọi dòng tài chính từ một mã bán hàng.

Ví dụ, một luồng liên công ty có thể tạo nhiều chứng từ ở các bên khác nhau. Nếu chỉ tiêu lấy từ dòng sổ cái, mã công ty trên dòng sổ cái thuộc phạm vi đã chọn là bằng chứng trực tiếp cho chiều kế toán. Muốn thêm tổ chức bán hàng, cần chỉ rõ lấy từ chứng từ thương mại nào, nối qua tham chiếu nào và liệu có bao nhiêu đối tác khớp cho một dòng fact.

Profit center được quản lý trong ngữ cảnh controlling area và có dữ liệu hiệu lực theo thời gian. Nó có thể được phân công cho nhiều mã công ty. Vì vậy:

- Không đặt quy tắc tổng quát `ProfitCenter → CompanyCode` như một hàm một-một.
- Không nối bảng phân công công ty rồi coi mọi công ty được phép của profit center là nơi doanh thu đã phát sinh.
- Không đổi mã công ty của dòng fact theo tên công ty lấy từ một danh mục khác.

## 2. Lập hợp đồng chiều trước khi dựng bộ lọc

Một hợp đồng chiều tốt trả lời được “giá trị này đến từ đâu, mang nghĩa gì, tại thời điểm nào và được dùng để làm gì”. Chỉ có bảng mã–tên chưa đủ.

| Trường cần chốt | Mã công ty | Tổ chức bán hàng | Trung tâm lợi nhuận |
|---|---|---|---|
| Nghĩa nghiệp vụ | Đơn vị sổ sách của fact được chọn | Trách nhiệm bán hàng của đối tượng thương mại đã xác định | Trách nhiệm quản trị được ghi nhận hoặc phân bổ theo quy tắc đã duyệt |
| Nguồn trên giao dịch | Trường công ty của đúng dòng kế toán | Trường nguồn hoặc tham chiếu tới billing/order đã xác minh | Trường profit center của đúng cấp dòng; không lấy tùy tiện từ header |
| Khóa phân tích có ngữ cảnh | Hệ nguồn, client và mã công ty | Hệ nguồn, client và mã tổ chức bán hàng | Hệ nguồn, client, controlling area và mã profit center |
| Phiên bản thuộc tính | Theo bản danh mục hoặc thời điểm được công bố | Theo cơ cấu đã chọn | Theo thời gian hiệu lực và phiên bản hierarchy cần dùng |
| Phạm vi hiển thị | Mã + tên được chọn theo ngôn ngữ | Mã + tên, phân biệt với sales office/group | Mã + tên; có thể thêm nút nhóm/hierarchy riêng |
| Dữ liệu chưa gán | Giữ dòng fact, phân loại ngoại lệ nếu trường bắt buộc bị thiếu | Phân biệt không áp dụng với thiếu ánh xạ | Không tự điền profit center gần giống; giữ nhóm chưa gán và số tiền |
| Quyền | Phạm vi công ty được phép | Phạm vi thương mại được phép nếu là tiêu chí phân quyền | Profit center hoặc tổ hợp quyền được duyệt |

Các khóa phân tích trong bảng là thiết kế của tầng tích hợp cho một landscape nhiều nguồn, không phải tuyên bố mọi CDS/API SAP đều có đúng cùng primary key. Ví dụ API profit center có thể biểu diễn cả ngày kết thúc hiệu lực trong khóa bản ghi phiên bản. Khi trích xuất, phải đối chiếu metadata của đúng đối tượng và phiên bản nguồn, sau đó ánh xạ sang hợp đồng phân tích.

### 2.1. Đừng làm mất mã khi chuẩn hóa

Giữ mã tổ chức dưới dạng chuỗi có định dạng đã thống nhất. Tên hiển thị có thể đổi hoặc trùng; không dùng tên làm khóa. Hai nguồn khác nhau có cùng `1000` không mặc nhiên là cùng công ty. Tương tự, `PC01` trong hai controlling area không được gộp chỉ vì giống mã.

Nếu cần một mã tổ chức tập đoàn dùng chung, tạo ánh xạ được quản lý rõ:

```text
(source_system, client, local_company_code)
    -> enterprise_company_member
    + hiệu lực
    + phiên bản quy tắc
    + người xác nhận
```

Không xóa khóa địa phương sau khi có mã tập đoàn. Người kiểm tra vẫn cần truy ngược về chứng từ và phân biệt các nguồn.

### 2.2. Tách ba trạng thái khi trường không có giá trị

1. **Không áp dụng:** loại giao dịch này không mang chiều bán hàng theo định nghĩa chỉ tiêu.
2. **Chưa ánh xạ:** nguồn có tham chiếu nhưng tầng dữ liệu chưa giải được giá trị.
3. **Thiếu hoặc không hợp lệ:** trường bắt buộc cho phạm vi nghiệp vụ bị trống hoặc không khớp danh mục.

Ba trạng thái không nên cùng biến thành một nhãn “Khác”. Báo cáo có thể hiển thị một nhóm tổng hợp, nhưng hồ sơ nghiệm thu phải giữ số dòng, số tiền và nguyên nhân riêng. Một khoản doanh thu chưa gán profit center không biến mất khỏi tổng công ty.

## 3. Kiểm soát quan hệ và thời gian khi ghép danh mục

### 3.1. Một chiều hiển thị không được âm thầm đổi grain

Giả sử fact có một dòng cho mỗi dòng doanh thu kế toán hợp lệ. Khi thêm tên công ty, mục tiêu thường là một bản danh mục đúng cho mỗi fact. Nếu nối thêm nhiều ngôn ngữ, nhiều kỳ hiệu lực hoặc nhiều bản phân công, một fact có thể trở thành nhiều dòng.

Các kiểm tra tối thiểu trước và sau phép ghép:

| Bằng chứng | Điều phải chứng minh |
|---|---|
| Số khóa fact duy nhất | Không mất hay sinh thêm khóa nghiệp vụ |
| Số dòng fact | Không tăng nếu hợp đồng là bổ sung thuộc tính một-một |
| Số đối tác khớp mỗi fact | Không có fact khớp hơn một bản thuộc tính hợp lệ |
| Tổng signed amount | Không đổi cho cùng phạm vi, tiền tệ và quy tắc số tiền |
| Tổng theo từng công ty | Không chuyển giá trị từ công ty này sang công ty khác |
| Không khớp | Có danh sách ngoại lệ, không bị inner join loại khỏi báo cáo |

Ghi cardinality `n:1` trong công cụ mô hình hóa không làm một tập dữ liệu trùng khóa trở nên duy nhất. Phải kiểm tra dữ liệu và điều kiện join thật. Một tổng tình cờ bằng nhau cũng không đủ: dòng dương và âm cùng bị nhân có thể che lỗi.

### 3.2. Bảng phân công chỉ nói “được gán”, không nói “đã phát sinh”

Một bảng profit center–company code có thể chứa:

| Controlling area | Profit center | Mã công ty được gán |
|---|---|---|
| K1 | PC01 | 1000 |
| K1 | PC01 | 2000 |
| K1 | PC02 | 1000 |
| K1 | PC03 | 2000 |

Nó hỗ trợ kiểm tra liệu một tổ hợp có nằm trong phân công hợp lệ. Nếu cần kiểm tra tồn tại, có thể dùng logic tương đương `EXISTS` theo **cả công ty của fact**, controlling area, profit center và phạm vi hiệu lực phù hợp. Không cần mở rộng một dòng doanh thu thành mọi công ty trong bảng.

Nếu yêu cầu thật sự là phân bổ một khoản chung sang nhiều đơn vị, đó là một phép biến đổi riêng: cần tỷ trọng, kỳ, tài khoản và bằng chứng tổng sau phân bổ bằng số tiền được phân bổ. Không gọi fanout do join là phân bổ.

### 3.3. Chọn cơ cấu lịch sử hay hiện hành bằng tham số có nghĩa

Hai yêu cầu sau đều có thể hợp lệ nhưng không tương đương:

- “Tháng 11, trách nhiệm thuộc nhóm nào theo cơ cấu có hiệu lực khi hạch toán?”
- “Đặt số tháng 11 vào cơ cấu quản trị hiện tại để so sánh với kế hoạch tháng tới.”

Với yêu cầu thứ nhất, xác định ngày dùng để chọn bản thuộc tính/hierarchy, chẳng hạn ngày hạch toán trong hợp đồng đã duyệt. Với yêu cầu thứ hai, ghi rõ ngày tham chiếu hiện hành và tên phiên bản hierarchy. Không thay thế âm thầm kết quả đã phát hành.

Giá trị `ProfitCenter` đã có trên fact và nhóm quản trị mà profit center được xếp vào là hai lớp khác nhau. Đổi nhóm hiển thị không có nghĩa được sửa mã profit center của chứng từ lịch sử.

Một thiết kế dimension thời gian có thể dùng khoảng nửa mở `[valid_from, valid_to_exclusive)`. Đây là quy ước ở mô hình minh họa; phải chuyển đổi đúng nếu nguồn dùng ngày kết thúc bao gồm. Không nối cả hai bản ở ngày biên và không chọn “bản mới nhất” cho mọi giao dịch.

```mermaid
flowchart TD
    A["Chốt chỉ tiêu và grain fact"] --> B["Lấy ba chiều từ nguồn hoặc tham chiếu đã kiểm chứng"]
    B --> C["Giữ ngữ cảnh hệ nguồn, client và controlling area"]
    C --> D["Chọn ngày tham chiếu và hierarchy"]
    D --> E["Kiểm tra số đối tác khớp mỗi fact"]
    E --> F{"Có thiếu hoặc nhiều bản khớp?"}
    F -->|Có| G["Giữ fact, ghi ngoại lệ và chặn kết luận chưa đủ căn cứ"]
    F -->|Không| H["Đối soát tổng và từng tổ hợp chiều"]
    G --> H
    H --> I["Áp quyền theo tổ hợp được duyệt"]
    I --> J["Nghiệm thu và công bố ngữ cảnh báo cáo"]
```

## 4. Sản phẩm mẫu: hồ sơ doanh thu ba chiều không đổi số gốc

### 4.1. Bối cảnh và dữ kiện giả định

Nhóm tài chính cần xem doanh thu tháng 11/2026 theo công ty; nhóm kinh doanh cần xem theo tổ chức bán hàng; controlling cần xem theo profit center và nhóm trách nhiệm. Số liệu dưới đây là **bộ dữ liệu học tập giả định**, không phải trích xuất từ tenant thật.

Phạm vi đã chốt:

- Hệ nguồn `ERP-A`, client `100`, controlling area `K1`, ledger `0L`.
- Chỉ lấy tám dòng doanh thu đã hạch toán trong tháng 11/2026, đúng bộ tài khoản được phê duyệt. Không gồm dòng thuế, phải thu hoặc chi phí.
- Đơn vị là **triệu VND**, cùng loại tiền; số đã được chuẩn hóa để doanh thu tăng mang dấu dương, giảm mang dấu âm.
- Khóa mỗi dòng gồm hệ nguồn, client, company code, năm tài chính, số chứng từ và số dòng. `J1`–`J8` chỉ là nhãn ngắn để đọc bảng, không thay khóa thực tế.
- `CompanyCode` và `ProfitCenter` lấy từ dòng fact. Tổ chức bán hàng được bổ sung qua tham chiếu chứng từ bán hàng đã kiểm tra mỗi dòng có tối đa một đối tác đúng. Luồng ví dụ là bán hàng do từng công ty ghi nhận riêng, không phải luồng liên công ty.
- Trong mẫu này, S10 và S11 thuộc 1000; S20 thuộc 2000. PC01 được gán cho cả 1000 và 2000, PC02 cho 1000, PC03 cho 2000.

| Dòng | Mã công ty | Tổ chức bán hàng | Profit center | Số tiền signed | Ghi chú |
|---|---|---|---|---:|---|
| J1 | 1000 | S10 | PC01 | +100 | Doanh thu bán hàng |
| J2 | 1000 | S11 | PC01 | +50 | Doanh thu bán hàng |
| J3 | 1000 | S10 | PC01 | −20 | Giảm doanh thu đã hạch toán |
| J4 | 1000 | S11 | PC02 | +40 | Doanh thu bán hàng |
| J5 | 2000 | S20 | PC01 | +80 | PC01 dùng ở công ty khác |
| J6 | 2000 | S20 | PC03 | +40 | Doanh thu bán hàng |
| J7 | 2000 | S20 | PC03 | −10 | Giảm doanh thu đã hạch toán |
| J8 | 2000 | S20 | Chưa gán | +20 | Fact vẫn hợp lệ cho tổng doanh thu; cần xử lý chiều quản trị |
| **Tổng** | | | | **300** | **8 khóa fact duy nhất** |

Không cộng các tổng theo công ty, theo sales organization và theo profit center với nhau: đó là ba cách phân nhóm của **cùng 300**, không phải ba nguồn doanh thu độc lập.

### 4.2. Kết quả chuẩn phải bàn giao

| Góc nhìn | Thành viên | Kết quả triệu VND |
|---|---|---:|
| Mã công ty | 1000 | 100 + 50 − 20 + 40 = **170** |
| Mã công ty | 2000 | 80 + 40 − 10 + 20 = **130** |
| Tổ chức bán hàng | S10 | 100 − 20 = **80** |
| Tổ chức bán hàng | S11 | 50 + 40 = **90** |
| Tổ chức bán hàng | S20 | 80 + 40 − 10 + 20 = **130** |
| Profit center, trong K1 | PC01 | 100 + 50 − 20 + 80 = **210** |
| Profit center, trong K1 | PC02 | **40** |
| Profit center, trong K1 | PC03 | 40 − 10 = **30** |
| Profit center, trong K1 | Chưa gán | **20** |

Mỗi góc nhìn cộng lại đều là 300. Bảng công ty–profit center còn phải giữ các ô 1000/PC01=130, 1000/PC02=40, 2000/PC01=80, 2000/PC03=30 và 2000/chưa gán=20.

### 4.3. Lỗi minh họa: nối bảng phân công làm 300 thành 510

Người dựng báo cáo nối fact với bảng phân công profit center–company code chỉ theo hệ nguồn, client, controlling area và profit center, bỏ quên công ty của fact. Mọi dòng PC01 khớp hai dòng phân công:

```text
Trước join: 8 dòng; tổng 300.
Các dòng PC01: 4 dòng; signed sum 210.
Sau join sai, giữ dòng chưa gán bằng left join:
  4 dòng PC01 thành 8 dòng, thêm một bản của mỗi giá trị;
  các dòng còn lại không đổi;
  12 dòng; tổng = 300 + 210 = 510.
```

Nếu sau đó dùng công ty của bảng phân công để nhóm, một khoản phát sinh ở 1000 còn có thể bị gán sang 2000. Việc đổi nhãn không sửa số liệu. Cũng không dùng `SUM(DISTINCT amount)` để “gỡ trùng”: J4 và J6 đều +40 nhưng là hai giao dịch hợp lệ khác nhau.

Phương án đúng giữ công ty phát sinh trên fact; bảng phân công được dùng để kiểm tra đúng tổ hợp. Danh mục profit center dùng một bản thuộc tính theo ngày tham chiếu cho khóa K1/PC01, không phải danh sách mọi công ty được phép.

### 4.4. Hồ sơ bàn giao hoàn chỉnh của mẫu

| Mục | Quyết định của mẫu | Bằng chứng nghiệm thu |
|---|---|---|
| Fact | Dòng doanh thu đã hạch toán, signed triệu VND | Danh sách tám khóa và phép cộng 300 |
| Công ty | Giá trị từ fact, khóa gồm ERP-A/100/company code | 1000=170, 2000=130; không lấy công ty của bảng phân công thay thế |
| Sales organization | Từ tham chiếu bán hàng được xác minh; mẫu không có dòng không áp dụng | S10/S11/S20=80/90/130; mỗi fact tối đa một tham chiếu |
| Profit center | Fact giữ K1/PC; danh mục và hierarchy chọn theo ngày tham chiếu | 210/40/30/20; danh sách J8 chưa gán |
| Ngôn ngữ tên | Chỉ một ngôn ngữ hiển thị mỗi lần xuất bản; fallback được ghi rõ | Không nhân dòng khi một mã có nhiều bản text |
| Phân công công ty–PC | Kiểm tra tổ hợp, không nhân fact | PC01 hợp lệ ở 1000 và 2000; số dòng vẫn tám |
| Thời gian | Báo cáo gốc dùng nhóm có hiệu lực tại ngày hạch toán | Snapshot quy tắc và ngày tham chiếu kèm bản công bố |
| Quyền | Theo các tổ hợp được duyệt ở mục 5, không theo bộ lọc giao diện | Ca đúng phạm vi, sai phạm vi, không có quyền và tổng hợp |
| Ngoại lệ | J8 thuộc tổng 300 nhưng vào hàng đợi bổ sung chiều quản trị | Ngoại lệ 1 dòng/20 triệu, không tự phân bổ |
| Trạng thái chấp nhận | Mẫu tính đúng theo dữ kiện; triển khai thật còn phải chạy trên tenant đích | Không coi bảng kỳ vọng là log kiểm thử thật |

Ba quyết định thiết kế quan trọng:

1. **Giữ chiều ghi nhận trên fact:** bảo toàn nơi phát sinh và đường truy nguồn; thay đổi danh mục không được chuyển doanh thu giữa công ty.
2. **Tách bản thuộc tính khỏi bảng phân công:** có thể kiểm tra PC01 dùng ở hai công ty mà không làm nhân doanh thu 210 thêm lần nữa.
3. **Giữ nhóm chưa gán có đo lường:** tổng tài chính vẫn đối chiếu được; controlling thấy rõ 20 chưa đủ căn cứ để quy trách nhiệm thay vì nhìn một tổng giảm còn 280.

### 4.5. Nhánh biên: profit center đổi nhóm sau kỳ báo cáo

Giả sử K1/PC01 thuộc nhóm `THUONG_MAI` đến hết 30/11, từ 01/12 thuộc nhóm `KHACH_HANG_CHIEN_LUOC`. Các fact tháng 11 không đổi. Khi mở lại báo cáo:

| Cách trình bày | Ngày/chính sách tham chiếu | 210 của PC01 được đặt ở đâu? | Tổng |
|---|---|---|---:|
| Lịch sử theo ngày hạch toán | Từng ngày tháng 11 | THUONG_MAI | 300 |
| Tái trình bày theo cơ cấu mới | Cơ cấu có hiệu lực 15/12 | KHACH_HANG_CHIEN_LUOC | 300 |

Hai báo cáo phải mang nhãn khác nhau và lưu đủ tham số để tái hiện. Chuyển 210 sang nhóm mới không phải chứng từ kế toán mới, cũng không cho phép đổi CompanyCode hay ProfitCenter trong fact.

Nếu danh mục có hai bản hiệu lực chồng lấn tại cùng ngày, không chọn ngẫu nhiên một bản cho “báo cáo chạy được”. Giữ fact, ghi lỗi nhiều bản khớp, sửa dữ liệu/quy tắc có trách nhiệm rồi chạy lại kiểm chứng. Nếu nguồn chỉ giữ cơ cấu hiện tại mà không có lịch sử, phải nói chưa thể chứng minh báo cáo cơ cấu quá khứ; không tự dựng lịch sử từ ngày tải file.

## 5. Phân quyền theo tổ hợp, không chỉ theo từng danh sách mã

Nhóm được quyền xem hai công ty không có nghĩa được xem mọi profit center trong hai công ty đó. Ngược lại, quyền xem PC01 trong công ty 1000 không tự mở PC01 trong công ty 2000.

Với chính sách mẫu đã được giả định phê duyệt:

| Tài khoản thử | Phạm vi | Kỳ vọng trên tám dòng |
|---|---|---|
| U-ALL | Cả hai công ty và mọi nhóm PC trong mẫu | 8 dòng; 300 |
| U-1000 | Công ty 1000 | 4 dòng; 170; không có công ty 2000 |
| U-2000 | Công ty 2000 | 4 dòng; 130, gồm 20 chưa gán |
| U-PAIR | (1000, PC01) **hoặc** (2000, PC03), cùng nguồn/client/K1 | J1/J2/J3/J6/J7; 130 + 30 = **160** |
| U-0 | Không có phạm vi dữ liệu | Không có chi tiết hay tổng doanh thu của tập dữ liệu |

Một cài đặt sai cho U-PAIR là:

```text
company_code IN (1000, 2000)
AND profit_center IN (PC01, PC03)
```

Nó tạo tích chéo các danh sách được phép, nhận thêm J5 của 2000/PC01 (+80), làm số thành **240** thay vì 160. Chính sách là tập **các cặp**, không phải hai tập độc lập. Khi có sales organization trong điều kiện, cũng phải giữ nghĩa tổ hợp ba chiều nếu đó là yêu cầu được duyệt.

SAP Datasphere có cơ chế Data Access Control để giới hạn dữ liệu theo tiêu chí; cách mô hình hóa quyền và ánh xạ người dùng phải được kiểm chứng cho đúng đối tượng, kết nối và phiên bản. Bài không khẳng định một bộ lọc trên story hay một file danh sách cặp tự tạo ra bảo mật đầu-cuối. Tài liệu SAP còn phân biệt đường tiêu thụ bên ngoài space với quyền của người làm mô hình ngay trong space: không lấy kết quả preview của người có quyền thiết kế rộng làm bằng chứng thay cho tài khoản tiêu thụ trên đường được bảo vệ.

Cần thử cả truy vấn chi tiết, ô tổng, drill, tải xuống và công cụ tiêu thụ được phép. Danh mục nhạy cảm và metadata cũng có thể lộ tổ chức ngoài quyền. Một người dùng không thấy dòng B nhưng vẫn thấy tổng A+B là lỗi, không phải “bảo vệ đủ ở mức chi tiết”. Thử bằng tài khoản thực sự đại diện, không lấy kết quả của admin làm bằng chứng.

## 6. Cách kiểm chứng mô hình trước khi đưa lên SAC

### 6.1. Chốt tập fact trước khi làm giàu

1. Lưu điều kiện phạm vi: nguồn, client, loại chứng từ/trạng thái, ledger, kỳ, tiền tệ, tài khoản và quy tắc signed amount.
2. Đối chiếu tám khóa và tổng 300 của case. Tách phép nhận lại cùng khóa khỏi một chứng từ hợp lệ có cùng số tiền.
3. Ghi riêng các trường chiều gốc và các trường được bổ sung; giữ tham chiếu nguồn của ánh xạ.
4. Kiểm tra chiều công ty trước, rồi sales organization, rồi profit center; sau mỗi lần thêm, so số dòng, khóa và tổng từng nhóm.
5. Kiểm tra text/hierarchy, thời gian và quyền sau đó; không chỉ kiểm một story cuối cùng.

### 6.2. SQL minh họa kiểm tra bội số

Tên dưới đây là mô hình chuẩn hóa của bài, **không phải tên bảng/CDS SAP có sẵn**. `fact_key` là khóa dòng đã xây dựng không va chạm; `valid_to_exclusive` là quy ước khoảng thời gian của mô hình.

```sql
SELECT f.fact_key, COUNT(p.profit_center) AS matched_versions
FROM revenue_fact f
LEFT JOIN profit_center_version p
  ON p.source_system = f.source_system
 AND p.client_id = f.client_id
 AND p.controlling_area = f.controlling_area
 AND p.profit_center = f.profit_center
 AND f.posting_date >= p.valid_from
 AND f.posting_date < p.valid_to_exclusive
GROUP BY f.fact_key
HAVING COUNT(p.profit_center) > 1;
```

Kỳ vọng truy vấn không trả dòng nào khi hợp đồng yêu cầu tối đa một bản thuộc tính theo ngày. Kiểm tra thiếu khớp là truy vấn khác; phải phân biệt fact không có PC được chấp nhận với fact có PC nhưng danh mục chưa tải đủ.

Để đối chiếu phân bổ theo hai chiều:

```sql
SELECT company_code,
       COALESCE(profit_center, 'UNASSIGNED') AS profit_center_bucket,
       COUNT(*) AS row_count,
       SUM(revenue_signed_vnd_million) AS revenue
FROM approved_revenue_fact
GROUP BY company_code, COALESCE(profit_center, 'UNASSIGNED');
```

Trong dữ liệu thật, không dùng một chuỗi placeholder có thể trùng mã thật; thiết kế member chưa gán và cờ trạng thái riêng. Cũng không thay mọi chuỗi rỗng bằng `NULL` trước khi kiểm tra quy ước nguồn. Bảng mẫu dùng `Chưa gán` cho dễ đọc.

Với bước đối chiếu, bộ truy vấn có quyền rộng chỉ dành cho người được duyệt kiểm tra toàn phạm vi. Nó không phải đường dữ liệu không bảo vệ để người dùng cuối truy cập. Phải kiểm tra đường dữ liệu được bảo vệ mà SAC hoặc ứng dụng tiêu thụ thực sự sử dụng.

## 7. Lỗi thường gặp và cách sửa

| Cách làm sai / biểu hiện | Hệ quả | Cách sửa có thể kiểm chứng |
|---|---|---|
| Dùng “Miền Bắc” làm khóa cho cả sales org và PC | Gộp các đối tượng khác nghĩa, tên đổi làm sai lịch sử | Giữ mã và ngữ cảnh từng chiều; tên chỉ là thuộc tính hiển thị |
| Điền công ty từ bảng phân công PC mà không dùng công ty fact | Dòng PC01 bị nhân hoặc chuyển công ty; case thành 510 | Kiểm tra đúng tổ hợp bằng công ty fact; tách danh mục thuộc tính khỏi bảng phân công |
| Ghép PC chỉ theo mã, bỏ controlling area/hệ nguồn | Nhận tên, nhóm hoặc quyền của đối tượng khác | Chốt khóa đủ từ metadata nguồn và hợp đồng tích hợp; thử mã trùng ở nguồn khác |
| Ghép mọi bản ngôn ngữ hoặc hiệu lực | Một fact có nhiều bản tên/nhóm, tổng tăng | Chọn ngôn ngữ và ngày tham chiếu; đo số đối tác khớp; chặn chồng lấn |
| Inner join loại J8 chưa có PC | Doanh thu còn 280, khoảng trống quản trị bị giấu | Giữ fact trong tổng, nhóm chưa gán 20 và danh sách xử lý có chủ sở hữu |
| Dùng danh mục hiện hành cho báo cáo lịch sử mà không nói rõ | Cùng bản báo cáo đổi phân bổ sau cơ cấu mới | Lưu chính sách và phiên bản; tách báo cáo lịch sử với tái trình bày hiện hành |
| Dùng `SUM(DISTINCT amount)` để chữa fanout | Hai giao dịch +40 hợp lệ bị gộp, mất doanh thu | Sửa quan hệ/key và kiểm tra khóa fact, không khử trùng theo số tiền |
| Quyền theo hai danh sách thay cho các cặp được duyệt | U-PAIR thấy 240 thay vì 160 | Giữ tổ hợp quyền và ca âm tính 2000/PC01; thử cả tổng lẫn chi tiết |

## 8. Bài thực hành

Các bài độc lập, không cộng số liệu của bài này sang bài khác. Dùng triệu VND trừ khi đề nêu khác.

### Bài 1. Chốt hợp đồng ba chiều

Một báo cáo có fact theo dòng doanh thu FI, CompanyCode trên dòng, SalesOrganization từ billing được nối qua tham chiếu item, ProfitCenter trên dòng và một danh mục PC có controlling area, hai ngôn ngữ cùng nhiều khoảng hiệu lực. Đội dự án định dùng tên tổ chức làm khóa và bản master mới nhất cho mọi năm.

Lập bảng ba dòng tương ứng ba chiều; với mỗi dòng, ghi nghĩa, nguồn, khóa/ngữ cảnh, cách chọn thuộc tính, trạng thái khi thiếu và người cần xác nhận. Nêu ít nhất hai bằng chứng để bác bỏ hoặc chấp nhận đề xuất dùng tên/bản mới nhất.

### Bài 2. Phát hiện tổng bị nhân

Fact gồm F1=(1000, PC-X, +100), F2=(2000, PC-X, −20), F3=(2000, PC-Y, +50). Cùng hệ nguồn/client/controlling area và kỳ. PC-X được phân công cả 1000 lẫn 2000; PC-Y chỉ 2000. Người dựng left join theo PC nhưng không theo công ty, không có dòng thiếu khớp.

Tính số dòng và tổng trước/sau join. Tính tổng đúng theo công ty. Đề xuất điều kiện hoặc cách kiểm tra bảng phân công để không nhân fact và ít nhất hai số đo dùng để nghiệm thu.

### Bài 3. Cơ cấu mới và dòng chưa gán

Tháng 11 có Q1=(PC-A,+70), Q2=(PC-B,+40), Q3=(chưa gán,+10). PC-A thuộc nhóm G-CU đến 30/11, từ 01/12 thuộc G-MOI. PC-B luôn thuộc G-ON-DINH. Báo cáo gốc dùng cơ cấu theo ngày hạch toán; báo cáo tái trình bày dùng ngày tham chiếu 15/12.

Lập hai bảng kết quả theo nhóm và tổng. Ghi nhãn/tham số cần lưu, và nêu cách xử lý nếu danh mục PC-A có hai khoảng cùng khớp ngày 15/12. Không được âm thầm bỏ Q3.

### Bài 4. Nghiệm thu quyền theo cặp

Có bốn dòng R1=(1000, PC-A,+60), R2=(1000, PC-B,+30), R3=(2000, PC-A,+80), R4=(2000, PC-B,−10). Người dùng U chỉ được cặp (1000, PC-A) hoặc (2000, PC-B). Người dùng V không có cặp nào.

Tính tổng đúng của U và tổng sai nếu triển khai bằng hai danh sách `company IN (1000,2000)` và `PC IN (PC-A,PC-B)`. Viết ít nhất bốn ca nghiệm thu bao gồm một ca tổng, một ca dòng ngoài cặp, một ca xuất dữ liệu và một ca cho V; phân biệt kỳ vọng với bằng chứng đã chạy.

## 9. Câu hỏi tự kiểm tra

1. Vì sao một profit center được gán cho hai công ty không làm doanh thu của một fact phát sinh ở cả hai công ty?
2. Khi thêm sales organization vào báo cáo FI, điều gì phải được chứng minh ngoài việc hai trường có cùng mã công ty?
3. Vì sao tổng toàn module không đổi nhưng báo cáo theo nhóm vẫn có thể sai?
4. Khi PC01 chuyển hierarchy, điều gì được thay ở bản tái trình bày và điều gì phải giữ trên fact?
5. Bộ lọc story chỉ cho chọn công ty 1000 có đủ chứng minh người dùng không thể biết số 2000 không? Vì sao?

## 10. Đáp án gợi ý

<details>
<summary>Đáp án bài thực hành</summary>

**Bài 1.** Một bảng hợp đồng phù hợp có thể như sau:

| Chiều | Nghĩa và nguồn | Khóa/ngữ cảnh | Thuộc tính và thiếu dữ liệu | Người xác nhận |
|---|---|---|---|---|
| Công ty | Đơn vị sổ sách của dòng FI; lấy CompanyCode fact | Nguồn/client/company code | Tên theo ngôn ngữ đã chọn; thiếu mã bắt buộc thành lỗi phạm vi | Chủ chỉ tiêu tài chính và chủ dữ liệu FI |
| Sales org | Trách nhiệm thương mại của billing; lấy qua tham chiếu item đã chứng minh | Nguồn/client/sales org; khóa ánh xạ fact–billing riêng | Tối đa một đối tác đúng; phân biệt không áp dụng và thiếu mapping | Chủ quy trình bán hàng và chủ tích hợp |
| Profit center | Trách nhiệm quản trị trên dòng | Nguồn/client/controlling area/PC; bản hiệu lực được chọn | Một ngôn ngữ và chính sách ngày/hierarchy; giữ fact chưa gán | Controlling và chủ master data |

Bác bỏ việc chỉ dùng tên khi có hai mã cùng tên hoặc một mã đổi tên. Bản mới nhất chỉ hợp lý cho góc nhìn hiện hành được yêu cầu rõ; báo cáo lịch sử cần bằng chứng hiệu lực và khả năng tái hiện. Cần log kiểm tra số đối tác khớp và đối chiếu tổng theo từng công ty trước/sau làm giàu.

**Bài 2.** Ban đầu có ba dòng, tổng `100 − 20 + 50 = 130`. Join sai làm F1 và F2 mỗi dòng xuất hiện hai lần, F3 một lần: năm dòng, tổng `100×2 − 20×2 + 50 = 210`. Tổng đúng theo công ty là 1000=100, 2000=30. Kiểm tra phân công theo đúng tổ hợp công ty của fact và PC có đủ ngữ cảnh, hoặc dùng điều kiện tồn tại thay vì mở rộng fact. Nghiệm thu ba khóa và ba dòng, tổng 130 và phân bổ 100/30; kiểm thêm mỗi fact khớp tối đa một bản thuộc tính nếu có làm giàu tên.

**Bài 3.** Hai bảng đầu ra cho cùng ba fact:

| Bản gốc: cơ cấu theo ngày hạch toán tháng 11 | Triệu VND |
|---|---:|
| G-CU | 70 |
| G-ON-DINH | 40 |
| Chưa gán | 10 |
| **Tổng** | **120** |

| Bản tái trình bày: cơ cấu tại 15/12 | Triệu VND |
|---|---:|
| G-MOI | 70 |
| G-ON-DINH | 40 |
| Chưa gán | 10 |
| **Tổng** | **120** |

Đổi nhóm của Q1 chuyển 70 từ G-CU sang G-MOI, không tạo hoặc xóa fact; Q2 và Q3 không đổi. Lưu phạm vi tháng 11, nhãn loại báo cáo, chính sách cơ cấu, ngày tham chiếu hoặc ngày fact, hierarchy/version và thời điểm dữ liệu được chốt. Hai bản hiệu lực cùng khớp ngày 15/12 là lỗi nhiều đối tác: giữ ba fact để đối chiếu 120, ghi Q1=70 vào ngoại lệ chưa xác nhận phân bổ và chặn công bố góc nhìn nhóm cho tới khi giải quyết. Không tự chọn một bản, không cộng 70 vào cả hai nhóm và không tự bỏ 10 chưa gán.

**Bài 4.** U nhận R1 và R4, tổng `60 − 10 = 50`. Hai danh sách độc lập nhận cả bốn dòng, tổng 160. Một bộ ca nghiệm thu:

| Ca | Thao tác bằng tài khoản thật | Kỳ vọng |
|---|---|---|
| U-TONG | Xem ô tổng của cùng phạm vi dữ liệu | 50, không phải 160 |
| U-NGOAI-CAP | Truy vấn/drill R2 và R3 | Không trả hai dòng dù company/PC riêng lẻ xuất hiện trong một cặp khác |
| U-XUAT | Xuất cùng tập dữ liệu qua đường được cho phép | Chỉ R1/R4; tổng 50; không lộ tổng rộng hơn qua file |
| V-KHONG-QUYEN | Xem chi tiết và tổng bằng V | Không có dữ liệu của tập được bảo vệ; không hé tổng 160 |

Đây là kỳ vọng. Bằng chứng phải có danh tính người thử, đường tiêu thụ, phạm vi/thời điểm dữ liệu và kết quả thực tế; một ảnh do admin chụp không xác minh chính sách của U hoặc V.

</details>

<details>
<summary>Đáp án câu hỏi tự kiểm tra</summary>

1. Phân công cho biết tổ hợp có thể được sử dụng, còn fact đã ghi rõ nơi phát sinh. Chỉ có nghiệp vụ phân bổ hoặc chứng từ khác được định nghĩa riêng mới sinh giá trị ở nơi khác; một join không phải nghiệp vụ đó.
2. Phải xác minh đối tượng thương mại, khóa tham chiếu và số đối tác khớp; xử lý dòng không áp dụng/thiếu ánh xạ và luồng liên công ty. Mã công ty giống nhau không chứng minh hai dòng thuộc cùng giao dịch.
3. Có thể chuyển nhầm cùng số tiền giữa công ty hoặc nhóm, hoặc nhân các dòng dương/âm triệt tiêu nhau. Phải đối chiếu khóa, số dòng và từng tổ hợp chiều, không chỉ grand total.
4. Bản tái trình bày có thể xếp cùng PC vào nhóm hiện hành đã chọn. Mã tổ chức ghi trên fact, số tiền, khóa và dấu vết chứng từ không được sửa âm thầm; lưu cả chính sách trình bày để giải thích chênh lệch nhóm.
5. Chưa đủ. Bộ lọc là hành vi giao diện; cần kiểm tra lớp bảo vệ dữ liệu và các đường truy cập khác, ô tổng, drill, xuất và quyền danh mục. Chỉ kết luận đạt sau khi thử tài khoản đúng phạm vi.

</details>

## 11. Checklist nghiệm thu hợp đồng chiều tổ chức

- [ ] Đã gọi tên rõ CompanyCode, SalesOrganization và ProfitCenter, không dùng “đơn vị kinh doanh” mơ hồ.
- [ ] Đã chốt grain fact, chỉ tiêu, quy tắc signed amount, kỳ, tiền tệ và tập chứng từ.
- [ ] Mỗi chiều có nguồn trực tiếp hoặc đường ánh xạ có khóa và bằng chứng.
- [ ] Khóa giữ hệ nguồn/client và controlling area khi cần; tên hiển thị không thay khóa.
- [ ] Mỗi fact có số đối tác khớp đúng hợp đồng sau khi ghép text, hiệu lực và hierarchy.
- [ ] Số khóa, số dòng và tổng signed không đổi sau bước chỉ bổ sung thuộc tính.
- [ ] Tổng theo công ty và các tổ hợp công ty–PC/sales org đã được đối chiếu độc lập.
- [ ] Dòng chưa gán/không áp dụng/thiếu mapping được phân biệt, có số dòng và số tiền.
- [ ] Báo cáo nêu rõ cơ cấu lịch sử hay hiện hành, ngày tham chiếu và phiên bản.
- [ ] Quyền theo tổ hợp được thử bằng tài khoản đại diện; không thay bằng các danh sách rời sai nghĩa.
- [ ] Ca không có quyền, ô tổng, drill và xuất dữ liệu đều không lộ phạm vi ngoài quyền.
- [ ] Chủ tài chính, bán hàng, controlling và dữ liệu xác nhận đúng phần trách nhiệm; các ca chưa chạy vẫn được ghi là chưa kiểm chứng.

## 12. Ghi nhớ

Chiều tổ chức là một phần của định nghĩa số liệu và quyền, không chỉ là nhãn để kéo vào biểu đồ. Chọn đúng nguồn cho từng chiều, kiểm soát quan hệ/thời gian, giữ các fact chưa gán và đối chiếu đến từng tổ hợp. Chỉ công bố ba góc nhìn khi giải thích được vì sao chúng cùng bắt nguồn từ một tập chứng từ mà không nhân, mất hay chuyển nhầm giá trị.

## 13. Tài liệu tham khảo

Các nguồn dưới đây dùng để kiểm tra khái niệm và khả năng SAP đã nhắc. Chọn tài liệu đúng edition, release, đối tượng và kết nối của hệ thống đích; bảng, SQL và mã tổ chức trong bài là mô hình học tập, không chứng minh một tenant đã cấu hình hay chạy các ca thử.

1. [SAP Help — Company Code](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/bc6b9325fedd4344a84412b2195064fa/95a3be532789b44ce10000000a174cb4.html): tra cứu vai trò đơn vị sổ sách và phạm vi company code trong SAP S/4HANA.
2. [SAP Learning — Understanding the Basics of the Sales Process](https://learning.sap.com/courses/exploring-end-to-end-business-processes-in-sap/mapping-the-sales-business-processes-to-the-lead-to-cash-process_d7351a67-36e6-4919-82c0-a89097ae5b92): kiểm tra quan hệ nhiều sales organization với một company code; quan hệ cấu hình không thay truy vết giao dịch.
3. [SAP Help — Profit Center](https://help.sap.com/docs/sap_s4hana_on-premise/b3438d89db5040508a3873ad6c6e55bc/4906ea5147be49438c3d2e8a31ff4718.html): xem ngữ cảnh controlling area, trường hiệu lực và khóa của đối tượng API cụ thể.
4. [SAP Learning — Creating Profit Center Master Data](https://learning.sap.com/courses/profit-center-accounting-in-sap-s-4hana/creating-profit-center-master-data): tra cứu master theo thời gian, company-code assignment và hierarchy quản trị.
5. [SAP Help — Modeling Data in the Data Builder](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/5c1e3d4a49554fcd8fcf199d664d1109.html): xác định chiều, text và mô hình phụ thuộc thời gian trong Datasphere.
6. [SAP Help — Wrong Cardinality](https://help.sap.com/docs/SUPPORT_CONTENT/datasphere/6125928681.html): đối chiếu vấn đề quan hệ dimension/fact và khai báo cardinality không khớp dữ liệu.
7. [SAP Help — Securing Data with Data Access Controls](https://help.sap.com/docs/SAP_DATASPHERE/d0ecd6f297ac40249072a44df0549c1a/a032e51c730147c7a1fcac125b4cfe14.html): tra cứu kiểm soát truy cập theo tiêu chí, đường tiêu thụ được bảo vệ và giới hạn của việc kiểm tra ngay trong space.
