# Kiểm tra năng lực work center và tính khả thi của lịch sản xuất

## 1. Vì sao phải kiểm tra năng lực?

Trong SAP Production Planning (PP), một kế hoạch có thể đủ nguyên vật liệu và đáp ứng tổng sản lượng tháng nhưng vẫn không sản xuất được đúng hạn: máy đã được xếp kín, ca làm việc trùng thời gian bảo trì, thiếu nhân lực vận hành hoặc một công đoạn trước chưa hoàn tất. Do đó, **ngày kế hoạch của lệnh không tự chứng minh năng lực thực tế**.

Bài học thuộc chủ đề **Hoạch định sản xuất** của **SAP Functional**. Phạm vi nghiệp vụ gồm cấu hình và kiểm chứng mua hàng, bán hàng, sản xuất, logistics, tài chính và kiểm soát chi phí; đối chiếu dữ liệu chủ, chứng từ và bút toán giữa các phân hệ nhằm tìm sai lệch. Ở đây, trọng tâm là xác minh từ **work center → công đoạn routing → nhu cầu năng lực → lịch khả dụng → lịch có thể thực thi**, sau đó đối soát với vật tư, xác nhận sản xuất và chi phí.

Sau bài học, người học có thể:

1. Phân biệt **năng lực khả dụng** (*available capacity*), **nhu cầu năng lực** (*capacity requirement*) và **mức sử dụng/tải** (*capacity load*).
2. Kiểm tra dữ liệu chủ work center, lịch ca, loại năng lực, công thức tính thời gian và routing.
3. Tính tải từng công đoạn theo số lượng sản xuất và nhận diện quá tải theo ngày/ca.
4. Đánh giá một phương án điều độ (*capacity leveling / finite scheduling*) cùng các ràng buộc liên công đoạn, vật tư và thời hạn.
5. Xác định dữ liệu và chứng từ SAP cần đối chiếu trước khi kết luận lịch sản xuất khả thi.

> **Lưu ý về sản phẩm SAP:** cách kiểm tra và điều độ khác nhau giữa SAP ERP/ECC PP, SAP S/4HANA PP, SAP S/4HANA embedded PP/DS và các ứng dụng Fiori theo phiên bản. Tên giao dịch được nêu trong bài chỉ là **điểm kiểm tra thường gặp** ở môi trường hỗ trợ; không mặc định mọi giao dịch đều có hoặc cùng chức năng trong mọi triển khai.

## 2. Mô hình nghiệp vụ: một lịch có “đủ chỗ” khi nào?

Một **work center** mô tả nơi thực hiện công đoạn, chẳng hạn máy CNC, dây chuyền đóng gói hoặc khu vực lắp ráp. Work center có thể liên kết một hay nhiều **capacity category** (ví dụ máy, nhân công, nhóm năng lực theo cấu hình), cùng thời gian làm việc, mức sử dụng và công thức tính nhu cầu. Trong routing, từng operation được gán work center và các **standard values** như setup, machine hoặc labor time.

| Khái niệm | Dùng để trả lời | Sai lầm thường gặp |
|---|---|---|
| Work center | Công đoạn chạy ở đâu, theo năng lực nào? | Chỉ nhìn mã work center mà không kiểm tra capacity category |
| Routing / operation | Công việc gì, thứ tự nào, cần bao nhiêu thời gian chuẩn? | Dùng thời gian của vật tư hoặc version routing cũ |
| Available capacity | Trong ngày/ca, nguồn lực thật sự có bao nhiêu thời gian hữu dụng? | Coi 8 giờ ca là 8 giờ máy chạy không gián đoạn |
| Capacity requirement | Lệnh sản xuất chiếm bao nhiêu thời gian ở work center? | Quên thời gian setup, base quantity, split hoặc công thức |
| Capacity evaluation | Khi nào và tại đâu bị nhàn rỗi/quá tải? | Chỉ xem tổng tuần nên bỏ qua một ngày quá tải |
| Capacity leveling | Sắp xếp lại lệnh để xử lý xung đột năng lực | Chỉ đổi ngày tổng thể mà không xét thứ tự operation |
| Finite scheduling | Gán operation vào slot khả dụng có giới hạn năng lực | Nhầm tất cả kết quả MRP với lịch hữu hạn đã được xác minh |
| Feasibility | Có thể làm xong trước hạn dưới mọi ràng buộc áp dụng? | Chỉ so tổng tải và tổng năng lực, bỏ qua phụ thuộc |

Thông thường MRP xác định nhu cầu cung ứng và thời điểm theo dữ liệu lập kế hoạch; **MRP chạy thành công không đồng nghĩa đã điều độ hữu hạn cho mọi công đoạn**. Các ngày của planned order hoặc production order có thể xuất phát từ basic-date scheduling, lead-time scheduling, hoặc cơ chế điều độ chi tiết tùy cấu hình.

### 2.1. Các lớp cần kiểm tra

~~~mermaid
flowchart TD
    A["Sales demand / PIR / MRP"] --> B["Planned order / production order"]
    B --> C["Routing + operation + work center"]
    C --> D["Standard values + formula + số lượng"]
    C --> E["Capacity category + lịch ca + downtime"]
    D --> F["Nhu cầu năng lực theo operation và thời gian"]
    E --> G["Năng lực khả dụng theo ngày/ca"]
    F --> H{"Có xung đột hoặc quá tải?"}
    G --> H
    H -->|Có| I["Capacity leveling / đổi nguồn / thêm ca"]
    I --> J["Kiểm tra liên công đoạn, vật tư, due date"]
    H -->|Không| J
    J --> K{"Lịch khả thi toàn chuỗi?"}
    K -->|Không| I
    K -->|Có| L["Phê duyệt, phát hành, theo dõi thực tế"]
~~~

**Năng lực của một máy không đủ đại diện cho toàn tuyến:** work center CNC còn chỗ nhưng work center đóng gói đã quá tải thì thành phẩm vẫn có thể trễ. Tương tự, máy có slot rảnh nhưng phụ tùng, khuôn, người có kỹ năng hoặc vật tư chưa sẵn sàng thì slot đó chưa dùng được.

## 3. Nguồn dữ liệu SAP cần kiểm tra trước khi tính

### 3.1. Work center và năng lực khả dụng

Trong môi trường có các giao dịch SAP GUI cổ điển, có thể kiểm tra master work center bằng **CR03** và thay đổi có kiểm soát bằng **CR02**; work center thường được tạo bằng **CR01**. Cấu trúc trường thực tế phụ thuộc loại work center và customizing.

| Nhóm trường/cấu hình | Câu hỏi kiểm chứng | Hậu quả nếu sai |
|---|---|---|
| Plant và work center | Đúng nhà máy, đúng resource sản xuất? | Cộng tải vào nhầm nhà máy hoặc dây chuyền |
| Capacity category | Đang đánh giá máy, nhân công hay nguồn lực khác? | Kết luận máy đủ trong khi nhân công thiếu |
| Số *individual capacities* | Có bao nhiêu máy/nguồn lực hoạt động song song? | Nhân đôi năng lực khi thực tế chỉ có một máy |
| Factory calendar | Ngày nghỉ, ngày làm việc, ngày đặc biệt? | Xếp lệnh vào ngày đóng xưởng |
| Shift interval và break | Giờ bắt đầu, giờ kết thúc, nghỉ giữa ca? | Đếm thời gian nghỉ thành giờ chạy máy |
| Utilization rate | Phần trăm thời gian được coi là hữu dụng theo mô hình? | Quá lạc quan hoặc áp dụng hao hụt hai lần |
| Capacity validity/interval | Lịch có hiệu lực cho ngày kế hoạch không? | Dùng năng lực của giai đoạn khác |
| Công thức tính và đơn vị | Cách chuyển standard values thành load? | Load theo phút bị diễn giải thành giờ hoặc ngược lại |
| Downtime/máy bảo trì | Lịch dừng đã được đưa vào capacity chưa? | Tải khả thi trên báo cáo nhưng máy đang bảo trì |

Một work center có thể khai báo **nhiều loại năng lực**. Kết luận máy đủ dựa trên capacity machine không có nghĩa labor category cũng đủ. Nếu tài nguyên gồm nhiều máy, còn phải kiểm tra các máy có **thật sự thay thế được nhau** về công nghệ, khuôn, người vận hành và lịch hoạt động hay không.

### 3.2. Routing, production version và thông số công đoạn

Đối chiếu routing của material–plant bằng chức năng tương ứng, ví dụ **CA03** ở môi trường áp dụng, và kiểm tra phiên bản sản xuất nếu hệ thống dùng production version để chọn tổ hợp BOM/routing. Mỗi operation cần xem:

- Work center được gán, operation number, control key, thời gian setup/machine/labor và **base quantity** làm cơ sở quy đổi.
- Công thức (*formula key*) trong work center hoặc capacity category có sử dụng những standard values nào. Không mặc định số phút setup hoặc processing hiển thị đã được xử lý giống nhau ở mọi configuration.
- Số lượng operation, scrap/yield nếu có, batch size, số split và các ràng buộc chỉ được chạy một hoặc nhiều operation song song.
- Quan hệ trước–sau giữa operation, thời gian queue, wait, move, overlap và thời gian chuyển công đoạn.
- Tính hiệu lực của routing, alternative sequence, production version hoặc thay đổi kỹ thuật tại ngày lập lịch.

**Ví dụ quan trọng:** standard value “30 phút/100 EA” không đồng nghĩa mọi lệnh đều cần đúng 30 phút. Với 600 EA và công thức tuyến tính phù hợp, processing time là (600 / 100 \times 30 = 180) phút; có thể còn setup, scrap, split hoặc điều chỉnh hiệu suất theo định nghĩa công thức.

### 3.3. Chứng từ kế hoạch và thực thi

| Nguồn xem xét | Nội dung đối chiếu | Ví dụ điểm tra cứu ở hệ thống hỗ trợ |
|---|---|---|
| Danh sách nhu cầu/cung ứng | PIR, sales order, planned order, production order, ngày và số lượng | **MD04** hoặc ứng dụng Fiori tương đương |
| Planned order | Vật tư, plant, số lượng, ngày dự kiến và phương án chuyển thành lệnh | **MD13**, giao diện hoạch định phù hợp |
| Production order | Basic dates, scheduled dates, operations, status, quantity | **CO03**, các ứng dụng quản lý lệnh |
| Năng lực work center | Available/required capacity và overload theo kỳ | **CM01**/capacity evaluation trong hệ thống hỗ trợ |
| Điều độ năng lực | Dispatch, reschedule, sequence operations | **CM21/CM25** hoặc ứng dụng điều độ được triển khai |
| Xác nhận thực tế | Thời gian setup/run, sản lượng tốt, phế phẩm và trạng thái công đoạn | Chứng từ confirmation, ví dụ **CO14** nếu áp dụng |
| Bảo trì và dừng máy | Khoảng downtime, maintenance order và tác động tới năng lực | Chức năng bảo trì SAP PM/EAM được triển khai |

Đọc **basic dates** của lệnh cùng **scheduled operation dates**: basic date đáp ứng một đích kế hoạch nhưng operation cuối có thể kết thúc sau due date. Cần đối chiếu cả trạng thái order (created, released, technically completed, confirmed…) để tránh đếm nhu cầu của lệnh đã hoàn tất hoặc bị hủy.

## 4. Tính năng lực và mức tải bằng số liệu có thể kiểm chứng

### 4.1. Công thức tính cơ bản

Đối với một work center có các ca độc lập, công thức minh họa cho một khoảng thời gian:

\[
\text{Năng lực khả dụng hiệu dụng (phút)} = 
\bigl(\text{Tổng phút ca}-\text{Phút nghỉ/không làm việc}\bigr)
\times \text{Số năng lực song song}
\times \text{Tỷ lệ sử dụng}
\]

Đối với operation có setup cố định và processing tuyến tính theo số lượng:

\[
\text{Nhu cầu năng lực (phút)} =
\text{Setup (phút)} +
\frac{\text{Số lượng operation}}{\text{Base quantity}}
\times \text{Processing time theo base quantity}
\]

\[
\text{Capacity load (\%)} =
\frac{\text{Tổng nhu cầu năng lực trong kỳ}}{\text{Năng lực khả dụng hiệu dụng trong kỳ}}
\times 100\%
\]

Khi chênh lệch nhu cầu lớn hơn khả dụng, **quá tải = nhu cầu − khả dụng**. Cả hai phải dùng **cùng capacity category, đơn vị thời gian, khoảng kỳ và quy tắc tính**. Một số mô hình SAP biểu diễn utilization bằng cách điều chỉnh thời gian hoặc năng lực; **không áp dụng cùng hệ số hao hụt hai lần**. Công thức trên phục vụ bài toán minh họa, còn kết quả trong SAP phải đối chiếu công thức và lịch của work center thực tế.

### 4.2. Ví dụ xuyên suốt: máy CNC ở nhà máy VN01

Giả sử tình huống đào tạo độc lập sau, với tất cả dữ liệu cần thiết đã cho:

| Thuộc tính | Giá trị giả định |
|---|---|
| Plant / work center | **VN01 / WC-CNC01** |
| Capacity category | Machine |
| Số máy song song tính năng lực | 1 |
| Ca ngày 12/01/2027 | 08:00–16:00 |
| Nghỉ giữa ca | 12:00–13:00 (60 phút) |
| Utilization dùng để tính khả dụng | 85% |
| Tình trạng kế hoạch | Không có bảo trì bổ sung; cùng material master/routing hiệu lực |
| Yêu cầu điều độ | Hai operation cần cùng máy trong ca này, không được chạy đồng thời |

Hai production order đều có operation trên WC-CNC01:

| Lệnh | Số lượng cần gia công | Setup | Machine time theo base quantity | Processing tính được | Tổng load |
|---|---:|---:|---:|---:|---:|
| **PO-A** | 600 EA | 60 phút | 30 phút / 100 EA | (600/100 \times 30 = 180) phút | **240 phút** |
| **PO-B** | 300 EA | 30 phút | 45 phút / 100 EA | (300/100 \times 45 = 135) phút | **165 phút** |
| **Tổng** | | | | | **405 phút** |

Năng lực khả dụng hiệu dụng trong ca:

~~~text
Khoảng ca                    = 8 giờ                    = 480 phút
Nghỉ giữa ca                 = 1 giờ                    =  60 phút
Thời gian hoạt động theo lịch = 480 - 60                 = 420 phút
Utilization theo giả định    = 85%
Năng lực hiệu dụng           = 420 x 0,85               = 357 phút

Load PO-A                    = 60 + (600 / 100 x 30)    = 240 phút
Load PO-B                    = 30 + (300 / 100 x 45)    = 165 phút
Nhu cầu                     = 240 + 165                = 405 phút
Quá tải hiệu dụng            = 405 - 357                = 48 phút
Mức tải                     = 405 / 357 x 100%         = 113,45%
~~~

**Kết luận:** theo mô hình năng lực đã khai báo, **WC-CNC01 quá tải 48 phút hiệu dụng (khoảng 13,45%)** trong ca 12/01/2027. Không thể gọi ca này là khả thi chỉ vì tổng thời gian thao tác danh nghĩa 405 phút nhỏ hơn 420 phút trên đồng hồ: mô hình đã dành phần chênh lệch để phản ánh utilization 85%. Muốn xác nhận vị trí bắt đầu/kết thúc của từng operation phải chạy cách điều độ khớp với công thức hiệu suất và ràng buộc giờ ca.

Nếu có **hai máy thực sự song song, tương đương và đủ người vận hành**, năng lực được tăng theo số capacity độc lập được cấu hình. Nhưng không được tự nhân đôi số máy từ một mã work center nếu các máy dùng chung một nguồn lực giới hạn (ví dụ một thợ setup hoặc một khuôn duy nhất).

### 4.3. Phương án xử lý overload

| Phương án | Tính toán sơ bộ | Điều kiện để thực thi |
|---|---|---|
| Chuyển operation PO-B sang ca/ngày sau | Ngày 12/01 chỉ còn 240/357 phút; ngày sau nhận 165 phút | PO-B có thể dời, ca sau có đủ năng lực, vật tư và đáp ứng due date |
| Thêm 60 phút ca có cùng 85% utilization | Tăng khoảng (60 \times 0,85 = 51) phút hiệu dụng; tổng (357 + 51 = 408) phút | Phê duyệt tăng ca, máy/người đủ điều kiện, thời gian thao tác và lịch làm việc thực sự phù hợp |
| Chuyển PO-B sang máy khác | Dời 165 phút nhu cầu khỏi WC-CNC01 | Máy thay thế hỗ trợ công nghệ, routing/production version hợp lệ và còn slot |
| Giảm setup nhờ sequence grouping | Giảm phần setup theo quy tắc chuyển đổi đã kiểm chứng | Setup thực sự có thể tiết kiệm; không tự sửa standard time để làm đẹp báo cáo |
| Tách số lượng/đổi lot size | Phân phối processing sang slot khác, có thể phát sinh setup mới | Công nghệ cho phép split, số lượng tối thiểu, vận chuyển WIP và deadline cho phép |
| Dời đơn hàng hoặc thương lượng ngày giao | Giảm xung đột ngày cam kết | Được phê duyệt bởi kế hoạch, bán hàng và khách hàng liên quan |

Trong ví dụ trên, **thêm một giờ tăng ca** tạo thêm 51 phút năng lực hiệu dụng, chỉ cao hơn tải 405 phút **3 phút**. Đó là phương án cân bằng số học với biên an toàn rất nhỏ, chưa đảm bảo khả thi khi có biến động thời gian thực tế, setup sequence hoặc trễ vật tư.

Mặt khác, **đẩy PO-B sang ngày 13/01/2027** giải quyết quá tải của ngày 12/01 trên giả định ngày sau có ≥165 phút hiệu dụng rảnh. Phương án bị loại nếu PO-B phải kết thúc trước ngày 13/01 hoặc operation sau không còn đủ thời gian.

## 5. Vì sao “tổng năng lực đủ” vẫn chưa chắc lịch khả thi?

### 5.1. Xung đột trong cùng time bucket

Báo cáo tải theo **tuần** có thể hiển thị công suất 2.000 phút và nhu cầu 1.800 phút, tức tổng vẫn đủ. Tuy nhiên nếu 1.200 phút nhu cầu tập trung vào thứ Hai, trong khi thứ Hai chỉ có 400 phút, tuần đó vẫn có xung đột cần điều độ. Hãy drill down từ tuần → ngày → ca → slot nếu mục tiêu là thời điểm bắt đầu/kết thúc chính xác.

**Tổng nhu cầu ≤ tổng khả dụng** là điều kiện cần trên một work center và khoảng kỳ được chọn; chưa phải điều kiện đủ. Với nhiều work center, cần kiểm tra đồng thời tính khả thi của từng capacity category, thứ tự công đoạn và khả năng đồng bộ vật tư.

### 5.2. Ràng buộc thứ tự giữa các công đoạn

Giả sử PO-A của ví dụ có hai operation:

| Operation | Work center | Điều kiện |
|---|---|---|
| 0010 – Gia công CNC | WC-CNC01 | 240 phút nhu cầu máy; phải hoàn tất trước bước 0020 |
| 0020 – Kiểm tra và đóng gói | WC-PACK01 | 90 phút nhu cầu; chỉ bắt đầu khi 0010 có đủ bán thành phẩm phù hợp |

Dù WC-PACK01 còn 90 phút vào đầu ca, operation 0020 **không được chạy trước khi WIP qua operation 0010**, trừ khi routing và cơ chế overlapping/transfer batch thực sự cho phép. Đồng thời phải xét queue, move, inspection, hàng lỗi và thời gian vận chuyển nội bộ. Kiểm tra due date của **thành phẩm hoàn tất**, không chỉ của công đoạn CNC.

### 5.3. Nguồn lực chia sẻ và sự kiện thực tế

Cần bổ sung các yếu tố có thể không được phản ánh đầy đủ trong một màn hình capacity evaluation:

- **Vật tư:** availability check BOM components, hàng thay thế, lot status, lịch giao từ MM, lượng đã cấp phát.
- **Nguồn lực dùng chung:** thợ setup, khuôn/đồ gá, dụng cụ kiểm tra, xe vận chuyển, điện/utility nếu có giới hạn cứng.
- **Bảo trì:** maintenance order, giờ downtime, hiệu chuẩn và khóa thiết bị theo PM/EAM.
- **Chất lượng:** thời gian inspection, trạng thái quality stock, tỉ lệ scrap/rework và yêu cầu hold theo QM.
- **Lịch công tác:** ngày nghỉ nhà máy, ca đặc biệt, tăng ca, kỹ năng nhân sự, chuẩn bị/thu dọn ca.
- **Cam kết giao hàng:** ngày customer request, thời gian giao vận SD/LE, thời gian kho và vùng đệm đã duyệt.
- **Chi phí:** overtime, subcontracting, năng lực thay thế, planned vs actual activity cost trong CO; phương án tăng ca có thể khả thi năng lực nhưng không đạt hạn mức chi phí.

Đặc biệt, một production order đã được **release** không chứng minh rằng nguyên vật liệu sẽ đến đúng giờ hoặc work center luôn còn slot. Trạng thái lệnh và kiểm tra khả dụng là hai chiều đánh giá cần đối chiếu.

## 6. Quy trình kiểm chứng SAP Functional từ dữ liệu chủ đến điều độ

### Bước 1 — Chốt phạm vi và kỳ đo

Xác định **plant, work center, capacity category, time horizon, time bucket, loại lệnh**, trạng thái tính vào tải và mốc báo cáo. Không trộn năng lực tính theo ca với tải tính theo tuần nếu chưa tổng hợp/phân bổ nhất quán. Kiểm tra múi giờ, ngày nghỉ và validity của lịch.

### Bước 2 — Xác nhận master data

Kiểm tra work center, các capacity interval, shift definition, number of individual capacities và utilization. Sau đó đối chiếu routing, alternative sequence, production version, standard values, base quantity, operation split và công thức sử dụng. Nếu routing thay đổi sau khi lệnh đã được tạo, kiểm tra dữ liệu nào đã được **copy vào lệnh** và liệu có cần cập nhật/scheduling lại theo quy trình hợp lệ.

### Bước 3 — Đối soát requirements của đơn hàng

Lấy danh sách planned order/production order liên quan; đối chiếu số lượng, operation, status, scheduled start/finish, work center và load. Cần rõ planned order và production order nào đã được chuyển đổi cho **cùng nhu cầu** để tránh đếm hai lần. Với xác nhận một phần, xử lý đúng **remaining quantity / remaining capacity** theo cấu hình, không mặc định tải gốc của lệnh vẫn nguyên.

### Bước 4 — Xem báo cáo tải và tìm nút thắt

Dùng capacity evaluation tương ứng hệ thống triển khai, ví dụ **CM01** trong môi trường hỗ trợ, để xem yêu cầu so với khả dụng. Tập trung vào **ngày/ca bị overload**, work center nút thắt và khoảng thiếu hụt. Phân loại nguyên nhân là sai master, thay đổi nhu cầu, lịch nghỉ, công đoạn kéo dài hay thứ tự điều độ.

### Bước 5 — Điều độ và kiểm tra khả thi

Trong hệ thống có chức năng capacity leveling như **CM21/CM25**, hoặc trong PP/DS với resource và lịch hữu hạn tương ứng, thử sequence/dispatch theo chiến lược được duyệt. Điều độ phải xét:

1. Giới hạn năng lực tại **đúng thời điểm**, không xếp hai operation tranh cùng resource vào một slot.
2. Quan hệ predecessor/successor và ràng buộc lead time, move/queue/overlap.
3. Availability vật tư và nguồn lực phụ trợ; production version/alternate work center có hiệu lực.
4. Thời hạn hoàn tất và hệ quả đến kế hoạch giao hàng, mua hàng, kho vận.
5. Kết quả sau khi lưu/recalculate trong hệ thống, không chỉ các vị trí tạm trên giao diện.

Khi đổi work center hoặc phương án công nghệ, cần đảm bảo routing/operation, định mức, chi phí và khả năng xác nhận thực tế vẫn đúng. Không “giải quyết” overload bằng cách sửa ngày due date trái cam kết hoặc loại bớt lệnh khỏi báo cáo mà không có căn cứ.

### Bước 6 — Phê duyệt, phát hành và đóng vòng phản hồi

Lưu lịch đã cân đối, nêu người phê duyệt và thời điểm snapshot. Theo dõi production order release, component staging, confirmation, goods issue và goods receipt. Sau thực thi, so **planned machine time, actual confirmed time, output, scrap, delay và capacity deviations** để cập nhật routing/capacity master khi có bằng chứng. Xem xét tác động chi phí thực tế đến CO và bút toán FI/MM liên quan; một bản ghi capacity load đơn thuần **không phải bút toán**.

### 6.1. Mẫu bảng đối soát

| Khóa kiểm tra | Lấy từ | Mục tiêu |
|---|---|---|
| Material–Plant–Production Version | Material/routing/order | Đúng phương án công nghệ |
| Order ID–Operation–Work Center | Production order/operation | Không thiếu hoặc đếm trùng operation |
| Capacity Category–Date–Shift | Work center/calendar | So tải và khả dụng trên cùng cơ sở |
| Operation Quantity–Base Quantity–Unit | Order và routing | Quy đổi đúng standard time |
| Setup/Processing Formula | Routing/work center | Tái lập được capacity requirement |
| Scheduled Start/Finish và Due Date | Order/operation | Chứng minh lịch đáp ứng hạn |
| Component Availability | BOM, tồn, receipt | Xác minh đủ vật tư ở thời điểm chạy |
| Release/Confirmation/Completion Status | Production order và execution | Không lên lịch nhầm phần đã thực thi |
| Planned vs Actual Time/Cost | PP confirmation, CO nếu áp dụng | Giải thích chênh lệch và hiệu chỉnh định mức |

## 7. Lỗi thực tế và cách truy nguyên

| Hiện tượng | Khả năng nguyên nhân | Phép kiểm chứng |
|---|---|---|
| CM01 báo work center quá tải bất thường | Routing chọn sai WC, công thức sai, số máy = 1 thay vì 2, load lệnh hủy | Kiểm tra routing/order, capacity master, status, requirement detail |
| Load thấp dù xưởng đang quá tải | Bỏ setup, standard time quá thấp, lịch ca quá dài, không tính downtime | Đối chiếu confirmation, PM downtime, lịch thực tế và standard values |
| Sau leveling tổng tuần đủ nhưng vẫn trễ | Operation tuần tự, hàng chưa về, xung đột ca hoặc giao nhận | Kiểm tra operation dates, component availability, sequence, downstream |
| Số liệu PP và shop floor lệch | Confirmation trễ, partial confirmation, scrap/rework, booking thiếu | So order ID, operation, posting/confirmation date và số lượng còn lại |
| Dời lệnh nhưng báo cáo load không đổi | Lịch chưa lưu, hệ thống chưa tái tính hoặc nguồn hiển thị khác | So dữ liệu được commit và refresh/recalculate đúng cơ chế |
| MRP lập thêm lệnh dù capacity đã đầy | Quy trình MRP không ràng buộc hữu hạn theo cùng resource | Tách kiểm tra nguồn cung khỏi finite scheduling và capacity leveling |
| WC đủ capacity nhưng giao hàng trễ | Packing, inspection, vận tải hoặc ngày ship là nút thắt | Theo dõi toàn bộ đường găng từ operation cuối đến giao hàng |
| Thay máy làm sai chi phí định mức | Work center mới có activity type/cost center/công thức khác | Đối chiếu PP routing với CO costing, kiểm tra định mức và actual |

Không được sửa master chỉ để một báo cáo có số đẹp. Ví dụ hạ machine time từ 45 xuống 30 phút/100 EA khi chưa có bằng chứng cải tiến thực tế sẽ làm kế hoạch nhìn bớt tải nhưng tăng nguy cơ trễ đơn hàng.

## 8. Ma trận kiểm thử kịch bản

| Test | Dữ kiện đầu vào | Kết quả mong đợi |
|---|---|---|
| **T1 – Tính đủ ca** | 08:00–16:00, nghỉ 60 phút, utilization 85%, 1 máy | Available = 357 phút hiệu dụng |
| **T2 – Quy đổi processing** | 600 EA, 30 phút/100 EA, setup 60 | Load PO-A = 240 phút |
| **T3 – Xác định overload** | Load 405 phút, available 357 phút | Quá tải = 48 phút, tải ≈113,45% |
| **T4 – Thêm ca có kiểm soát** | Thêm 60 phút, cùng 85%, không thay đổi công nghệ | Available theo giả định = 408 phút, còn biên 3 phút; phải kiểm chứng slot |
| **T5 – Dời lệnh** | Dời PO-B = 165 phút sang ca sau, còn hạn giao | Ca đầu giảm tải; ca sau phải kiểm tra available và operation kế tiếp |
| **T6 – Ngày bảo trì** | Máy dừng 2 giờ trong ca, chưa phản ánh capacity | Lịch trước đó phải được tái kiểm tra, không chấp nhận slot dừng máy |
| **T7 – Sai routing** | Order dùng routing version cũ | Đánh dấu discrepancy, kiểm tra có được đổi operation trong lệnh hay không |
| **T8 – Hai năng lực song song** | Cấu hình 2 machines nhưng một thợ setup duy nhất | Machine có thể đủ; labor/setup resource phải được kiểm tra riêng |
| **T9 – Thiếu vật tư** | Machine slot rảnh, component chỉ về sau ngày bắt đầu | Lịch không khả thi ở ngày đặt; xem ngày availability và phương án chuyển lịch |
| **T10 – Công đoạn sau trễ** | CNC đủ công suất, packing không còn slot trước due date | Lịch toàn tuyến chưa khả thi |

## 9. Bài tập tự kiểm tra và đáp án

### Đề bài

1. Tính thời gian khả dụng và tải của WC-CNC01 trong ví dụ ngày 12/01/2027; báo cáo có quá tải hay không.
2. Vì sao tổng nhu cầu 405 phút vẫn bị đánh giá quá tải khi độ dài làm việc sau nghỉ là 420 phút?
3. Nếu PO-B được phép chuyển sang ngày 13/01, điều kiện nào phải được kiểm tra trước khi đánh dấu lịch khả thi?
4. Nếu có thêm một máy CNC cùng công nghệ nhưng chỉ một nhân viên setup, được phép kết luận năng lực đã tăng gấp đôi hay không?
5. MRP hoàn tất và tạo planned order có đồng nghĩa công đoạn được xác nhận đủ capacity hữu hạn không?

<details>
<summary>Đáp án tự đối chiếu</summary>

1. Available = ((480-60) \times 0,85 = 357) phút; tải (240+165=405) phút; overload (48) phút; mức tải (405/357 \times100\%\approx113,45\%\).
2. Giả định utilization 85% làm năng lực **hiệu dụng** chỉ còn 357 phút. Phải thống nhất cách SAP tính thời gian/năng lực và tránh trừ hao hụt hai lần.
3. Kiểm tra ca 13/01 còn ít nhất 165 phút hiệu dụng (theo cùng mô hình), PO-B chưa trễ due date, vật tư sẵn sàng, trình tự công đoạn và work center sau đủ slot; lưu và đối chiếu kết quả scheduling.
4. **Chưa thể.** Capacity machine có thể tăng nếu hai máy chạy song song thực sự; setup labor trở thành nút thắt nếu không đủ người hoặc không chia được công việc. Phải kiểm chứng cả hai loại năng lực.
5. **Không.** MRP có thể xác lập nhu cầu và ngày theo logic riêng; cần capacity evaluation, leveling hoặc finite scheduling được cấu hình cho đúng resource, cùng kiểm chứng ngày/ca và phụ thuộc.

</details>

## 10. Checklist trước khi chấp nhận lịch sản xuất

- [ ] Đúng plant, work center, capacity category và validity của master data.
- [ ] Routing/production version, base quantity, standard values và công thức phù hợp với lệnh đang được điều độ.
- [ ] Lịch ca, nghỉ, hiệu suất, số năng lực song song và downtime được tính nhất quán.
- [ ] Load từng ngày/ca không vượt available của các nguồn lực bắt buộc, hoặc có phương án overload được phê duyệt.
- [ ] Các operation tuân thủ trình tự, queue/move/inspection và không tranh cùng slot năng lực hữu hạn.
- [ ] Vật tư, khuôn/đồ gá, nhân lực, bảo trì và kiểm tra chất lượng hỗ trợ được lịch.
- [ ] Operation cuối hoàn tất đủ sớm so với due date và thời gian logistics; các thay đổi được phê duyệt.
- [ ] Lịch sau leveling được lưu và đối chiếu với order/operation dates thực tế.
- [ ] Có liên kết planned–actual để phân tích sai lệch thời gian, sản lượng, tiến độ và chi phí.

**Nguyên tắc kết luận:** một lịch khả thi phải chứng minh được **đúng nơi sản xuất, đủ năng lực đúng thời điểm, đúng thứ tự công đoạn, đủ đầu vào và hoàn tất trước hạn**. Số tổng theo tuần hoặc một trạng thái MRP thành công chỉ là một phần bằng chứng; SAP Functional cần theo dõi xuyên suốt từ dữ liệu chủ qua production order, lịch operation đến xác nhận và phát sinh nghiệp vụ thực tế.
