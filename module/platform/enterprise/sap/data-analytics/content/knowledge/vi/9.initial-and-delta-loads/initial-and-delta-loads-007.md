# Xử lý dữ liệu đến muộn trong cửa sổ chốt số

> **Trọng tâm bài học:** xử lý chứng từ thuộc kỳ báo cáo nhưng được ghi nhận, truyền tới hoặc công bố sau các mốc khác nhau trong chuỗi SAP. **Nguyên tắc cốt lõi:** giữ riêng kỳ nghiệp vụ, biên dữ liệu nguồn và phiên công bố; chỉ nạp bù phần thực sự thiếu của đúng phiên, không dịch ngày chứng từ, bỏ số âm hoặc lấy tổng mới nhất thay bằng chứng đầy đủ.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt chứng từ được ghi muộn tại nguồn với thay đổi đã có ở nguồn nhưng bị chậm trên đường tải.
2. Viết hợp đồng kỳ báo cáo, thời gian chờ, biên dữ liệu và điều kiện phát hành có thể kiểm chứng.
3. Tính số đúng cho từng phiên bằng tập khóa, công ty, số tiền có dấu và đơn vị nhất quán.
4. Thiết kế nạp bù, đọc chồng lấn và kiểm tra liên tục phù hợp cơ chế delta được nguồn SAP hỗ trợ.
5. Bàn giao số đã công bố, số điều chỉnh và hồ sơ ngoại lệ mà không che việc trễ hạn hoặc mở rộng quyền.

## 1. “Đến muộn” phải trả lời được muộn so với mốc nào

Một chứng từ mang ngày hạch toán 30/06 không nhất thiết đã có thể đọc được trong mọi báo cáo lúc 23:59 ngày đó. Nó có thể được ghi vào nguồn sau nửa đêm, đã được nguồn xác nhận nhưng chưa qua đường truyền, đã có trong bảng đích nhưng chưa qua mô hình tiêu thụ, hoặc đã có trong mô hình mà một bản import của SAP Analytics Cloud vẫn chưa cập nhật. Các trường hợp này cần cách xử lý khác nhau.

Câu “dữ liệu tháng 6 bị muộn” vì thế chưa đủ để giao việc. Người xử lý phải xác định bốn điều: đối tượng nào, mốc nào, thiếu tại tầng nào và kết quả được phép công bố theo hợp đồng nào.

| Dấu hiệu | Phân loại ban đầu | Bằng chứng cần tìm | Không nên kết luận ngay |
|---|---|---|---|
| Ngày hạch toán tháng 6, nguồn chỉ ghi nhận sau biên nguồn đã chốt | Ghi nhận muộn so với phiên nguồn | Khóa dòng, ngày nghiệp vụ, thời điểm thay đổi được nguồn xác nhận, biên phiên | Pipeline đã làm mất dòng |
| Nguồn đã có dòng trước biên, đích chưa nhận hoặc chưa áp dụng | Trễ thu nhận/áp dụng | Đoạn thay đổi, trạng thái theo đối tượng, count và khóa tại các tầng | Chuyển chứng từ sang kỳ sau là cách sửa |
| Bảng hiện trạng đúng nhưng báo cáo còn cũ | Trễ biến đổi/tiêu thụ | Phiên bảng, mô hình, cache/import, request và bộ lọc thực tế | Nguồn chưa ghi sổ |
| Một tài khoản không thấy dòng mà tài khoản khác thấy | Có thể khác quyền | Danh tính chạy, quyền hiệu lực, phạm vi dữ liệu ở nguồn và đích | Thấy ít dòng là lỗi tải |
| Số ròng bằng nguồn nhưng thiếu các dòng dương/âm bù nhau | Mất độ đầy đủ bị tổng che | Count, tập khóa, tiền từng khóa, tổng dương/âm | Không có ảnh hưởng vì tổng vẫn đúng |

Phạm vi bài này là **cửa sổ chốt số của sản phẩm dữ liệu**. Nó không hướng dẫn mở lại kỳ kế toán, thay đổi ngày hạch toán, sửa hoặc xóa bút toán SAP thật. Quyết định ghi sổ và đóng/mở kỳ thuộc quy trình nghiệp vụ được phân quyền riêng. Khi phát hiện một chứng từ được ghi muộn hợp lệ, nhóm phân tích phải phản ánh đúng chính sách phiên báo cáo, không “sửa dữ liệu cho kịp giờ”.

Các tên trường, trạng thái kiểm soát, mã phiên và vị trí thay đổi trong ví dụ dưới đây là thiết kế học tập. Không coi chúng là tên CDS, cột SAP chuẩn hoặc API có sẵn trên mọi edition. Với hệ thống thật, cần ánh xạ từng khái niệm tới đối tượng được phép dùng và bằng chứng nguồn tương ứng.

## 2. Viết hợp đồng chốt số bằng ba cửa sổ và một hạn phát hành

### 2.1. Cửa sổ nghiệp vụ không phải cửa sổ trích xuất

**Cửa sổ nghiệp vụ** quyết định dòng thuộc báo cáo nào. Ví dụ: ngày hạch toán từ đầu ngày 01/06 đến trước đầu ngày 01/07 theo lịch đã chốt, ledger 0L, hai công ty và các trạng thái được phép.

**Cửa sổ thay đổi nguồn** quyết định trạng thái dữ liệu nguồn nào được dùng cho phiên. Nó phải dựa vào cơ chế theo dõi thay đổi/ảnh nguồn đủ căn cứ, không đơn thuần lấy ngày hạch toán lớn nhất. Một dòng ghi vào 01/07 có thể vẫn mang ngày hạch toán tháng 6 và phải được nhận bằng delta nếu nguồn hỗ trợ loại thay đổi đó.

**Cửa sổ thu nhận và áp dụng** mô tả công việc kỹ thuật đưa đúng tập thay đổi tới đích. Đích có thể nhận trễ, nhận lại hoặc nhận các phần song song. Việc nhận được một dòng có vị trí cao chưa chứng minh mọi đoạn trước đó đã được áp dụng bền vững.

**Hạn phát hành** là thời điểm người dùng mong có phiên đủ điều kiện. Đây là cam kết dịch vụ, không phải bằng chứng rằng nguồn đã đầy đủ. Nếu hết hạn mà còn khoảng trống, phải ghi trễ/chưa đủ điều kiện thay vì tự nâng mốc hoàn tất.

### 2.2. Những trường tối thiểu của hợp đồng

| Thành phần | Nội dung phải chốt | Ví dụ của bài |
|---|---|---|
| Chỉ tiêu | Measure, dấu, trạng thái nghiệp vụ | Tổng giá trị phát sinh doanh thu có dấu của dòng đã ghi sổ |
| Hạt và khóa | Định danh đủ để thay/nhận lại không tạo giao dịch giả | Hệ thống, ledger, công ty, năm, chứng từ, dòng |
| Kỳ nghiệp vụ | Vai trò ngày, lịch, hai biên | PostingDate từ 01/06/2026 đến trước 01/07/2026 |
| Múi giờ | Zone của hợp đồng và của timestamp nguồn | Ví dụ dùng UTC+07:00, không phải giờ trình duyệt |
| Biên nguồn của phiên | Trạng thái nguồn nào được chứng nhận | C1: qua vị trí giả lập 105, tương ứng biên 00:10 |
| Thời gian chờ | Cho phép nhận thêm gì, không cho phép gì | Chờ pipeline bắt kịp C1; không tự đưa thay đổi sau C1 vào R1 |
| Hạn công bố | Giờ dự kiến, cách báo trễ | R1 dự kiến 00:15 ngày 01/07 |
| Chính sách điều chỉnh | Tạo phiên mới hay thay phiên hiện hành | Giữ R1 bất biến; R2 có biên mới và cầu nối |
| Phục hồi | Cơ chế tiếp tục/đọc lại được hỗ trợ | Tiếp tục từ trạng thái đã áp dụng được xác minh, không tự sửa token |
| Độ đầy đủ | Count, khóa, dấu, nhóm, lỗi | Đủ khóa và amount từng khóa, không có dòng lỗi chưa xử lý |
| Quyền | Danh tính thu nhận và người tiêu thụ | Thu nhận hai công ty, U-A/U-B chỉ đọc công ty tương ứng |
| Bằng chứng | Các phiên, log, query và người xác nhận | Contract, nguồn kiểm soát, ứng viên, kết quả retest, manifest |

Thời gian chờ có hai ý nghĩa dễ bị trộn. Doanh nghiệp có thể cho phép nguồn ghi thêm chứng từ tới 00:10 cho phiên R1; sau đó nhóm kỹ thuật chờ đường tải bắt kịp tập nguồn này. Nếu đến 00:23 mới bắt kịp C1, đó là chậm công bố R1, không phải tự động kéo biên nguồn R1 tới 00:23.

Nếu tổ chức muốn mỗi lần mở báo cáo đều thấy mọi chứng từ mới nhất thuộc tháng 6, có thể thiết kế một góc nhìn **đang cập nhật**. Góc nhìn đó phải mang nhãn khác với phiên R1 đã phát hành. Không thể đồng thời hứa “R1 bất biến” và âm thầm cho R1 thay đổi theo dữ liệu hiện tại.

### 2.3. Điều kiện hoàn tất không chỉ là một timestamp

Một điều kiện công bố mẫu là:

```text
Được công bố phiên R khi:
  contract và tập quyền đã được chốt;
  ảnh/biên nguồn của R có bằng chứng tái tạo;
  mọi thay đổi cần thiết tới biên đã được áp dụng theo semantics đúng;
  không còn khoảng trống, lỗi dữ liệu hoặc đối tượng chưa bắt kịp;
  tập khóa và giá trị từng khóa khớp nguồn kiểm soát;
  tổng theo công ty, dấu và mã tiền khớp;
  mô hình tiêu thụ đọc đúng cùng phiên;
  kiểm thử quyền của phiên đạt;
  người có thẩm quyền xác nhận phạm vi công bố.
```

Thời gian `LastRefreshAt` mới chỉ nói về một thao tác hoặc tầng cụ thể. Đừng gọi nó là “dữ liệu tới thời điểm X” nếu chưa chứng minh được ý nghĩa đó. Khi nguồn không cung cấp một mốc toàn cục, hợp đồng phải giữ nhiều mốc theo object/partition hoặc một phương pháp đối chiếu khác đã được kiểm chứng; không bịa một watermark chung để làm đẹp dashboard.

## 3. Chọn cơ chế SAP phù hợp trước khi nới cửa sổ đọc

### 3.1. Với CDS generic delta và BW, safety interval có phạm vi

[Tài liệu SAP về tải dữ liệu từ ABAP CDS](https://learning.sap.com/courses/implementing-data-provisioning-in-sap-bw-4hana/loading-data-using-abap-cds-views) mô tả cơ chế delta dựa trên trường ngày/timestamp và các khoảng an toàn để xử lý chênh lệch giữa dấu thời gian thay đổi với thời điểm bản ghi có thể được đọc, gồm kiểm tra lại vùng an toàn và đối chiếu khóa/hash. Điều đó không có nghĩa mọi CDS, mọi consumer đều dùng cùng một tham số hoặc cùng cách xử lý dòng đọc lại.

Cần xác minh đúng view, delta field, annotation, release, consumer và semantics cập nhật đích. Một cột PostingDate do nghiệp vụ quyết định không tự trở thành dấu thời gian sửa đổi đáng tin cậy. Dòng hạch toán tháng 6 được tạo vào tháng 7 sẽ bị bỏ qua nếu thiết kế chỉ đọc ngày hạch toán sau ngày lớn nhất đã gặp.

Tài liệu [Using Generic BW Deltas](https://help.sap.com/docs/SAP_BW4HANA/c785be6ce177492a825d45527a2a389d/cc3c3473cd93460b9ed506e7f25cd3a7.html) nói về generic delta của DataSource trong phạm vi được nêu, gồm nguồn không phải SAP. Không lấy một tùy chọn BW-local trong tài liệu ấy rồi mặc định đó là cấu hình ODP-managed CDS hoặc Datasphere replication flow.

**Khoảng an toàn không thay thế tính đúng của nguồn:** nếu ứng dụng không cập nhật delta field khi thay đổi dòng, hoặc một thay đổi xuất hiện sau độ trễ mà thiết kế bao phủ, chỉ tăng lịch chạy chưa chắc tìm lại được nó. Cần mở ngoại lệ và dùng phương án kiểm chứng/nạp bù được tuyến hỗ trợ.

### 3.2. Đọc chồng lấn cần cách áp dụng không nhân tiền

Giả sử một cơ chế được phép đọc lại đoạn gần nhất. Có thể cùng dòng xuất hiện ở hai lượt vì overlap. Cách xử lý phụ thuộc loại dữ liệu:

- Nếu đích là **bảng hiện trạng**, phải nhận diện khóa đầy đủ và áp dụng bản ảnh/thứ tự theo hợp đồng, không append mỗi lần thấy khóa.
- Nếu nhận **delta cộng dồn**, mỗi sự kiện phải được nhận diện và áp dụng theo semantics được tài liệu hóa; không coi một amount là bản ảnh chỉ vì nó mang số dương.
- Nếu đích giữ **log thô**, lưu nhiều lần nhận để điều tra có thể hợp lệ, nhưng báo cáo hiện trạng không được cộng mọi bản sao nhận lại.
- Dòng doanh thu âm hợp lệ khác với delete image. Dấu amount không phải cờ xác định thao tác kỹ thuật.

Không viết một tác vụ bên ngoài tự lùi hoặc reset delta pointer SAP khi chưa có thủ tục được nguồn/consumer hỗ trợ và phê duyệt. Đọc lại một khoảng ngày bằng một API khác cũng chưa chứng minh nó có cùng quyền, trạng thái hay khóa như luồng delta chính.

### 3.3. Replication flow: tần suất chạy khác độ mới được bảo đảm

Trong SAP Datasphere, khả năng Initial/Delta phụ thuộc [tổ hợp nguồn và đích](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/10891192186c4920b08939a7b46adc79.html). [Run settings](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/3f5ba0c5ae3944c1b7279bb989a2a5b5.html) phân biệt chạy theo delta interval với chạy tại lịch định sẵn. Khoảng chờ của một vòng và thời gian xử lý thực tế đều ảnh hưởng lúc thay đổi tới đích; đặt lịch dày không tự tạo cam kết độ mới đầu-cuối.

Trước khi thay tần suất, lưu connection type, object, load type, run setting và kết quả đo ở đúng tenant. Kiểm tra cả thời gian chờ, backlog, lỗi theo object và bước tiêu thụ. Theo cách diễn giải trong [Monitoring Flows](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/b661ea0766a24c7d839df950330a89fd.html), không đồng nhất trạng thái Active của một luồng dài hạn với “đã bắt kịp biên chốt”. Với kiểu chạy theo lịch, một run kết thúc cũng chỉ là một bằng chứng kỹ thuật cần đối chiếu.

[Tài liệu về các replication flow run hiện có](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/da62e1ee746448e8bc043e1be4377cbe.html) có các hành vi khác nhau cho pause, resume và stop, kể cả tùy chọn cleanup theo kiểu chạy. Vì vậy, hồ sơ phục hồi phải ghi chính xác thao tác và việc giữ trạng thái; không dùng một quy tắc chung “stop rồi run là tiếp tục”. Bài này không thực hiện thao tác nào trên tenant thật.

### 3.4. Không dừng kiểm chứng ở bảng nhận dữ liệu

Báo cáo có thể đi qua các chặng: thu nhận, hiện trạng đã áp dụng, biến đổi, mô hình được tiêu thụ rồi SAC. Nếu SAC dùng import, [lịch/refresh job của model](https://help.sap.com/docs/SAP_ANALYTICS_CLOUD/00f68c2e08b941f081002fd3691d86a7/6aa6a99d4eb5467896c4fd47bc9c7642.html) là một chặng riêng. Nếu dùng live, vẫn cần xác minh model/query/bộ lọc đang đọc đúng phiên được phép; chữ live không tạo khả năng khôi phục một phiên lịch sử đã mất.

Lưu mốc theo tầng với ý nghĩa rõ: thời điểm thấy sự kiện ở staging, thời điểm áp dụng, phiên model, phiên được công bố và lần refresh tiêu thụ. Chỉ tính độ trễ khi hai timestamp có cùng đồng hồ hoặc đã được chuẩn hóa và biết độ chính xác.

## 4. Ví dụ hoàn chỉnh: số tháng 6 có ba biên khác nhau

### 4.1. Hợp đồng và dữ kiện nguồn

Doanh nghiệp học tập có hai công ty: A tương ứng mã 1000, B tương ứng mã 2000. Nguồn S1, ledger 0L, năm tài chính 2026; đơn vị trong mọi bảng số là **triệu VND**. Không có tỷ giá, thuế hoặc đơn vị tiền hỗn hợp. Các dòng đã ghi sổ; số âm đã nằm trong `SignedAmount` và phải được giữ.

Khóa đầy đủ là `(SourceSystem, Ledger, CompanyCode, FiscalYear, Document, Item)`. Tên J01–J10 là nhãn ngắn của khóa, không phải số chứng từ SAP chuẩn. Mọi dòng có Item 10; không được bỏ các thành phần còn lại khi triển khai.

- Kỳ tháng 6 dùng PostingDate: `[01/06/2026, 01/07/2026)` theo múi giờ UTC+07:00.
- Biên C1 của R1 là trạng thái nguồn đã xác nhận qua vị trí 105, ở mốc 00:10 ngày 01/07. Hạn công bố R1 dự kiến 00:15.
- Biên C2 của R2 là trạng thái qua vị trí 109, ở mốc 00:30 cùng ngày. Hạn công bố R2 dự kiến 00:35.
- `SourcePosition` trong bài là một thứ tự có thẩm quyền của **nguồn giả lập duy nhất**, giúp tự tính tập đúng. Nó không phải ODQ token hay timestamp thay thế được cho mọi nguồn SAP.
- Fixture chỉ có dòng tạo mới. J02/J05 là dòng điều chỉnh âm hợp lệ; J10 là dòng đảo của J09, không phải lệnh xóa J09.
- Nguồn kiểm soát C1/C2 và bảng giao dịch được giữ bất biến để đối chiếu. Trên SAP thật phải xác minh cách giữ snapshot/lịch sử tương đương, không giả định có thể truy vấn mọi trạng thái quá khứ bằng một câu lọc.

Các timestamp trong bảng là giờ địa phương UTC+07:00; nếu chỉ ghi giờ thì ngày là 01/07, ngoại trừ các ô ghi rõ 30/06. Cột cuối là lúc staging nhìn thấy dòng lần đầu, **chưa tự chứng minh** nó đã được áp dụng vào phiên báo cáo.

| Khóa ngắn | Công ty | Document/Item | PostingDate | Giá trị | Vị trí nguồn | Nguồn xác nhận | Staging nhận lần đầu |
|---|---|---|---|---:|---:|---|---|
| J03 | B/2000 | 82001/10 | 30/06/2026 | +150 | 100 | 30/06 23:42 | 30/06 23:44 |
| J01 | A/1000 | 81001/10 | 30/06/2026 | +200 | 101 | 30/06 23:52 | 30/06 23:54 |
| J02 | A/1000 | 81002/10 | 30/06/2026 | −40 | 102 | 30/06 23:57 | 30/06 23:59 |
| J06 | B/2000 | 82002/10 | 01/07/2026 | +90 | 103 | 00:02 | 00:03 |
| J04 | B/2000 | 82003/10 | 30/06/2026 | +70 | 104 | 00:04 | 00:17 |
| J05 | A/1000 | 81003/10 | 30/06/2026 | −30 | 105 | 00:09 | 00:23 |
| J07 | B/2000 | 82004/10 | 30/06/2026 | +25 | 106 | 00:12 | 00:14 |
| J08 | A/1000 | 81004/10 | 30/06/2026 | +60 | 107 | 00:18 | 00:19 |
| J09 | A/1000 | 81005/10 | 30/06/2026 | +15 | 108 | 00:24 | 00:26 |
| J10 | A/1000 | 81006/10 | 30/06/2026 | −15 | 109 | 00:25 | 00:27 |

Cách đến không theo thứ tự trong fixture minh họa các phần staging song song. Không suy rằng mọi giao thức SAP gửi một stream đảo thứ tự như bảng này. Trong triển khai phải dùng bằng chứng liên tục và thứ tự do chính tuyến cung cấp; không tự sắp timestamp để thay một cơ chế commit khác.

### 4.2. Tập đúng của R1 và ứng viên sai lúc 00:15

Tập đúng của R1 gồm J03/J01/J02/J04/J05: năm dòng thuộc tháng 6 và nằm trong biên C1. J06 đã ở nguồn nhưng mang PostingDate tháng 7 nên không thuộc báo cáo tháng 6. J07 cũng mang ngày tháng 6 nhưng nguồn chỉ xác nhận sau C1, vì thế không thuộc R1.

```text
R1 công ty A = +200 −40 −30 = 130
R1 công ty B = +150 +70     = 220
R1 tổng ròng               = 350 triệu VND
R1 tổng dương              = 420
R1 tổng âm                 = −70
R1 tập khóa                = {J01, J02, J03, J04, J05}
```

Tại 00:15, staging mới có J03/J01/J02/J06/J07. Nếu query ứng viên đã giữ đúng biên C1 và tháng 6, nó chỉ trả J01/J02/J03, tổng 310. Thiếu J04 +70 và J05 −30, tức phần thiếu ròng +40. **Chưa được công bố** dù đã tới giờ dự kiến.

Nếu bỏ biên C1 để “lấy mới nhất”, J07 +25 lọt vào. Query trả 335, có vẻ gần 350 hơn nhưng trộn hai phiên nguồn. Kết quả này vẫn thiếu hai dòng của C1 và chứa một dòng của phiên sau. Không sửa nó bằng cách bù thêm 15 vào tổng.

| Phạm vi R1 | Khóa nguồn cần có | Giá trị nguồn | Đích đúng biên lúc 00:15 | Đích trừ nguồn | Phần phải khôi phục |
|---|---:|---:|---:|---:|---|
| A | 3 | 130 | 160 | +30 | J05 −30 |
| B | 2 | 220 | 150 | −70 | J04 +70 |
| Tổng | 5 | 350 | 310 | −40 | Hai khóa, ròng +40 |

Hai công ty lệch ngược dấu. Chỉ nhìn delta tổng −40 không cho biết đã thiếu một dòng âm và một dòng dương. Xử lý đơn giản “tải bù 40” sẽ không khôi phục được lịch sử chứng từ và kết quả theo quyền.

### 4.3. Chờ bắt kịp C1 không phải dời C1

J04 đến staging lúc 00:17; J05 tới lúc 00:23. Giả định bộ thử đã kiểm chứng áp dụng bền vững và không còn khoảng trống tới 105 ngay sau lần nhận 00:23. Đó là điều kiện riêng của fixture, phải thay bằng quan sát thật khi triển khai.

Lúc này, có thể tạo ứng viên R1 từ C1: vẫn năm khóa và 350, không phải lấy mọi dòng đang nằm trong bảng hiện tại. J07 và J08 đã có ở raw nhưng thuộc biên sau nên ở lại staging/hiện trạng liên tục, không lọt vào phiên C1.

R1 được phát hành lúc 00:24, trễ 9 phút so với hạn 00:15. Manifest R1 giữ `SourceBoundary=C1`, `PublishedAt=00:24`, các số kiểm soát và định danh phiên model. Không đổi PublishedAt về 00:15 để báo đúng SLA, cũng không đổi SourceBoundary thành 00:24 để làm mốc có vẻ mới.

Trước 00:23, thấy vị trí lớn nhất 107 không đủ chứng minh đã có đủ tới 107 vì J05/105 còn thiếu. Sau 00:23, việc đủ tới 107 cũng không cho phép bỏ qua yêu cầu giữ C1 riêng. Tiến độ thu nhận và lựa chọn phiên là hai kiểm soát độc lập.

### 4.4. R2 phản ánh nguồn mới, không phải “sửa sai” R1 hợp lệ

Theo C2, tập tháng 6 có thêm J07/J08/J09/J10. Chín khóa là J01/J02/J03/J04/J05/J07/J08/J09/J10. Tập raw có mười khóa vì còn J06 của tháng 7.

```text
Phần thêm sau C1 = +25 +60 +15 −15 = +85
R2 công ty A    = 130 +60 +15 −15 = 190, sáu khóa
R2 công ty B    = 220 +25         = 245, ba khóa
R2 tổng ròng    = 350 +85         = 435 triệu VND
R2 tổng dương   = 520
R2 tổng âm      = −85
```

R2 dự kiến công bố 00:35. Giả định mọi dòng tới C2 đã được nhận, áp dụng, mô hình hóa và kiểm quyền trước giờ đó. Chỉ khi quan sát các cổng thật sự đạt mới ký R2. Từ dữ liệu của fixture có thể tính oracle, chưa thể tuyên bố một tenant SAP đã chạy thành công.

Cầu nối **R1 đã công bố → R2** chỉ là +85 do biên nguồn mở rộng. Phần +40 từng dùng để khôi phục ứng viên R1 thiếu dòng không được cộng thêm lần nữa. Một cầu nối rõ có hai đoạn, hai ý nghĩa:

| Chuyển trạng thái | Giá trị trước | Delta | Giá trị sau | Ý nghĩa |
|---|---:|---:|---:|---|
| Ứng viên R1 thiếu dòng → R1 đủ C1 | 310 | +70 −30 = +40 | 350 | Khôi phục phần pipeline chưa bắt kịp của cùng C1 |
| R1 đã công bố → R2 đủ C2 | 350 | +25 +60 +15 −15 = +85 | 435 | Thay đổi hợp lệ tại nguồn sau C1 |

Không gọi cả +125 từ 310 tới 435 là “do nguồn ghi muộn”. Trong đó +40 thuộc sai khác thu nhận so với C1, +85 thuộc phiên nguồn mới. Sự phân loại này quyết định nhóm nào xử lý và người nào phê duyệt tái công bố.

### 4.5. Cặp triệt tiêu làm tổng đúng trước khi tập đúng

Ngay sau khi đủ tới vị trí 107, dữ liệu tháng 6 có bảy khóa và tổng 435. Sau khi nhận J09/J10, vẫn 435 nhưng chín khóa. Nếu R2 yêu cầu đủ tới 109 mà đích chỉ có tới 107, R2 vẫn FAIL độ đầy đủ.

| Ứng viên cho R2 | Số khóa tháng 6 | Dương | Âm | Ròng | Quyết định |
|---|---:|---:|---:|---:|---|
| Mới đủ tới 107 | 7 | 505 | −70 | 435 | Chưa đủ C2; thiếu J09/J10 |
| Đủ tới 109 | 9 | 520 | −85 | 435 | Đúng oracle số liệu; còn phải kiểm các cổng khác |

J10 là bản đảo mang giá trị −15 và tham chiếu J09. Giữ cả hai khóa trong chỉ tiêu phát sinh có dấu này. Xóa J09 vì có bản đảo mà vẫn cộng J10 sẽ làm sai số; lọc bỏ cả cặp vì ròng 0 sẽ làm mất chứng từ dù giữ tổng.

### 4.6. Sản phẩm bàn giao và các quyết định thiết kế

Hồ sơ `LATE-CLOSE-01` gồm hợp đồng, bảng mười dòng, các ảnh nguồn C1/C2, ứng viên R1 lỗi và retest, hai manifest công bố cùng cầu nối. Người nhận phải tự tính lại được 350 và 435 từ các khóa, không chỉ nhìn ảnh KPI.

Bốn quyết định thiết kế có lý do cụ thể:

1. **Dùng PostingDate cho kỳ, không dùng ArrivalAt.** J04/J05 tới ngày 01/07 nhưng thuộc tháng 6; J06 đến sớm hơn J04 vẫn thuộc tháng 7.
2. **Khóa biên nguồn cho mỗi phiên.** J07 đã tới trước J05 không làm nó được đưa vào C1. Nếu dùng “mọi dòng đã nhận”, phiên sẽ phụ thuộc thứ tự truyền.
3. **Giữ raw liên tục và phiên công bố riêng.** Tiếp tục thu nhận không buộc dừng nguồn khi chốt; nhưng cần khả năng dựng C1 đúng nghĩa, không chỉ đọc bảng hiện tại sau mọi thay đổi.
4. **Đối chiếu khóa và số theo dấu trước khi phát hành.** Hai dòng ±15 làm R2 cùng tổng khi thiếu; hai công ty lệch ngược dấu trong ứng viên R1 không thể sửa bằng một khoản bù tổng.

```mermaid
flowchart TD
    A["Chốt contract kỳ, quyền và biên C1"] --> B["Giữ ảnh nguồn C1 có thể đối chiếu"]
    B --> C["Theo dõi đoạn thay đổi tới C1"]
    C --> D{"Đã áp dụng đủ và không còn lỗi?"}
    D -->|"Chưa"| E["Giữ ứng viên HOLD, lưu khóa thiếu"]
    E --> F["Tiếp tục hoặc nạp bù theo cơ chế hỗ trợ"]
    F --> C
    D -->|"Rồi"| G["So khóa, amount, công ty, dấu và quyền"]
    G --> H{"Mọi cổng cùng phiên đạt?"}
    H -->|"Không"| E
    H -->|"Có"| I["Công bố R1 và ghi trễ thực tế nếu có"]
    I --> J["Nguồn sau C1 tiếp tục được thu nhận"]
    J --> K["Lập C2, đối chiếu và cầu nối +85"]
    K --> L["Công bố R2, giữ R1 bất biến"]
```

Bảng sau là **quan sát giả lập có chủ đích**, dùng để dạy cách ra quyết định; không phải log đã thực thi trên SAP.

| Cổng | Given và When | Quan sát giả lập và quyết định |
|---|---|---|
| G1: đúng phạm vi | Dùng tháng 6/C1, đọc ảnh nguồn đã giữ | Năm khóa/350; J06 không thuộc kỳ, J07 ngoài biên; PASS oracle |
| G2: đúng hạn | Đến 00:15, so ứng viên đúng biên | Ba khóa/310, thiếu J04/J05; HOLD công bố, ghi nguy cơ trễ |
| G2-R: phục hồi cùng biên | Sau sửa đường tải, bắt kịp đủ 105 lúc 00:23 | Năm khóa, A130/B220, dương 420/âm−70; PASS dữ liệu C1, không xóa quan sát lỗi |
| G3: không trộn biên | Giữ raw có J07/J08, dựng lại C1 | R1 vẫn 350/năm khóa; nếu 435 thì FAIL phiên |
| G4: R2 đủ tập | Yêu cầu C2 nhưng ứng viên chỉ tới 107 | Bảy khóa/435; FAIL dù số ròng trùng oracle |
| G4-R: nhận đủ cặp | Áp dụng J09/J10 theo semantics fixture | Chín khóa/435, dương 520/âm−85; PASS số liệu C2 |
| G5: replay | Từ mỗi phiên đã đủ, nhận lại chính phạm vi C1 hoặc C2 theo semantics hiện trạng của bộ thử; hai lượt này độc lập | R1 vẫn 5 dòng vật lý/5 khóa, A130/B220, 420/−70/350; R2 vẫn 9 dòng vật lý/9 khóa, A190/B245, 520/−85/435. Mọi amount theo khóa không đổi; không append thành 10/700 hoặc 18/870. PASS replay chỉ cho hai phạm vi đã thử |
| G6: tiêu thụ và quyền | U-A/U-B đọc và export R1/R2 | Đúng ma trận ở mục 5.4; chưa chạy SAP thật thì ghi NOT_TESTED runtime |
| G7: bàn giao | Kiểm lại manifest và người xác nhận | R1 phát hành 00:24, C1 không đổi; R2 có +85 và phiên riêng; ký có phạm vi |

Nếu sau khi thu nhận đủ J05 mà model vẫn trả 310, không được tự ký G2-R chỉ vì staging đã có nó. Giữ phiên lỗi, kiểm tra các tầng chưa áp dụng, bộ lọc và phiên model, sửa đúng tầng rồi tạo quan sát mới. Mọi PASS trong bảng phải được thay bằng bằng chứng môi trường thật trước khi ký triển khai sản xuất.

**Retest tầng tiêu thụ, nối G6:** giả lập model đã đúng C1 nhưng bản import của U-A còn J01/J02 và 160 như tình huống B ở Bài 5. Lượt `G6-bad` phải FAIL đầu-cuối dù model của U-AB có đủ 350. Sau khi sửa đúng lịch/job import, mapping phiên hoặc filter gây lỗi và chạy lại theo quy trình, lượt `G6-R` phải trả U-A đúng J01/J02/J05, ba khóa và 130; U-B vẫn J03/J04, hai khóa và 220. Mở lại R1 sau R2 vẫn phải giữ các kết quả C1 ấy, trong khi R2 cho U-A sáu khóa/190 và U-B ba khóa/245. Lưu cả quan sát lỗi, phiên model/import trước–sau và kết quả export; không trích xuất lại vô hạn hoặc cho U-A xem B để làm hai tổng giống nhau.

**Phiếu kết luận mẫu `LATE-CLOSE-01/R1-R2`:** oracle, kiểm tra tập và các lượt sửa trong hồ sơ đủ để chứng nhận **phép tính fixture**: C1 là năm khóa/350, C2 là chín khóa/435; phần khôi phục ứng viên R1 là +40, phần đổi biên R1→R2 là +85, không cộng lặp. R1 công bố 00:24 vẫn trễ 9 phút; PASS dữ liệu sau sửa không biến vi phạm giờ phát hành thành đạt hạn. Người phụ trách dữ liệu xác nhận định nghĩa/kỳ và cầu nối; người vận hành xác nhận continuity, phần đã áp dụng và giờ thực; người phụ trách model/quyền xác nhận G6 trên từng danh tính. Đây là phân công của ví dụ, không phải role SAP chuẩn. Chưa có quan sát SAP thật thì ghi `NOT_TESTED` cho hỗ trợ tuyến, snapshot có thể tái tạo, phục hồi/continuity thực, độ mới và quyền runtime; không dùng kết quả mô phỏng để ký production hoặc cam kết SLA sau C2.

## 5. Hiện thực kiểm soát mà không biến báo cáo thành một bộ lọc giờ tùy ý

### 5.1. Giữ trạng thái thu nhận, áp dụng và công bố tách biệt

Một bảng theo dõi logic có thể lưu các trường sau. Đây là **schema kiểm soát do bài đề xuất**, không khẳng định có đúng các cột này trong monitor SAP.

| Nhóm | Trường logic | Câu hỏi được trả lời |
|---|---|---|
| Danh tính | SourceObject, Consumer, Environment, RunId | Đang nói về tuyến nào? |
| Hợp đồng | ContractVersion, SchemaVersion, ScopeId | Có thay đổi định nghĩa giữa các lượt không? |
| Tiến độ nguồn | SourceBoundaryEvidence | Căn cứ nào nói thay đổi tới đâu đã tồn tại? |
| Tiến độ nhận | ReceivedEvidence, PendingSegments | Đã nhận gì, còn khoảng trống nào? |
| Tiến độ áp dụng | AppliedEvidence, ErrorCount | Phần nào đã ghi bền vững theo semantics đúng? |
| Phiên báo cáo | CandidateId, PublishedVersion, SourceBoundary | Người dùng đọc ảnh nào? |
| Kiểm soát | KeyCount, PositiveTotal, NegativeTotal, NetByCompany | Kết quả có tái tính được không? |
| Phê duyệt | Decision, DecidedAt, ResponsibleRole | Ai cho phát hành với giới hạn nào? |

Không dùng `MAX(SourcePosition)` từ một bảng raw thay cho bằng chứng liên tục nếu chưa chứng minh semantics. Trong fixture, sau khi thấy 106 mà còn thiếu 104/105, maximum lớn nhất chỉ nói đã thấy J07. Với nhiều nguồn thật, thậm chí không có phép so sánh một token giữa hai object.

Cũng không cập nhật applied chỉ vì request đã nhận đủ bytes. Sau crash giữa đọc và ghi, consumer phải phục hồi theo thủ tục hỗ trợ và chứng minh trạng thái đích. Đối với nội dung được áp dụng nhiều bước, cần biết mốc nào là commit thật của phần người dùng sẽ đọc.

### 5.2. Mã giả cho cổng công bố

Mã sau mô tả quyết định, không phải chương trình gọi SAP hoặc hướng dẫn thay đổi queue/token. Các hàm về biên nguồn cần triển khai bằng cơ chế đã được tuyến xác nhận.

```text
function evaluate_candidate(contract, boundary, source_oracle, candidate):
    assert contract.version is approved
    assert source_oracle.identifies(boundary, contract.scope)

    if not native_continuity_evidence.covers(boundary):
        return HOLD("Chưa chứng minh bắt kịp biên nguồn")
    if unresolved_data_errors(boundary) > 0:
        return HOLD("Còn dòng chưa diễn giải hoặc chưa áp dụng")

    expected = source_oracle.rows_in_business_scope(contract)
    actual = candidate.rows_for_same_version_scope_and_identity()

    if keys(actual) != keys(expected):
        return FAIL("Khác tập khóa", missing_keys, unexpected_keys)
    if any_business_field_or_signed_amount_differs(actual, expected):
        return FAIL("Khác giá trị theo khóa")
    if totals_by_company_currency_and_sign(actual) != controls(expected):
        return FAIL("Khác số kiểm soát")
    if not consumer_version_and_access_tests_pass(candidate):
        return HOLD("Chưa đạt tầng tiêu thụ hoặc quyền")

    return READY_FOR_AUTHORIZED_PUBLICATION(candidate.manifest)
```

`READY` không thay chữ ký nghiệp vụ nếu quy trình yêu cầu xác nhận. Đừng để một test luôn đúng vì nó lấy cả expected và actual từ cùng bảng đích lỗi. Nguồn kiểm soát phải có căn cứ độc lập đủ để bác bỏ candidate.

### 5.3. Nạp bù nên giữ lũy đẳng và không sửa công thức kỳ

Đối với fixture, việc khôi phục R1 cần đúng hai khóa J04/J05 trong biên C1, không phải tự đưa các thay đổi sau C1 vào R1. Trên tuyến thật, thao tác phục hồi có thể kéo lại nhiều dữ liệu hơn vì unit của nguồn không trùng hai khóa thiếu. Điều bắt buộc là áp dụng đúng semantics và cuối cùng chỉ có trạng thái hợp lệ, không đếm bản nhận lại như một khoản tiền mới.

Quy trình kiểm soát gồm:

1. Lưu bằng chứng candidate lỗi và điểm áp dụng đã xác minh; dừng việc phát hành sai, không nhất thiết dừng ngay luồng đang thu nhận tốt.
2. Khoanh đoạn/đối tượng chưa đủ bằng log native và đối chiếu khóa; xác định lỗi lọc số âm, đường tải, áp dụng hay model.
3. Chọn thủ tục tiếp tục/nạp bù hỗ trợ đúng tuyến, kiểm tra retention, baseline và khả năng khôi phục. Nếu không còn đủ lịch sử, báo cần kế hoạch tái khởi tạo có kiểm soát.
4. Áp dụng vào vùng ứng viên hoặc hiện trạng theo thiết kế được duyệt; không append một full snapshot lên bảng đang được cộng tổng.
5. Đọc lại cả tập đúng của phiên, không chỉ hai dòng vừa tới; kiểm không có J07 chen vào C1.
6. Thử nhận lại cùng phạm vi một lần trong môi trường thử: cùng khóa và số tiền, không nhân đôi.
7. Chỉ nâng bằng chứng hoàn tất và phát hành khi tất cả cổng liên quan đạt; giữ lịch sử quyết định trước/sau.

Một hành vi “upsert” đúng khóa chưa đủ nếu có after-image cũ tới sau bản mới hoặc nếu đích phải phản ánh xóa vật lý mà đường nạp bù chỉ thêm/sửa. Fixture này không có cập nhật/xóa hiện trạng; khi nguồn thật có, phải bổ sung ca riêng và không lấy PASS tạo mới làm bằng chứng bao phủ chúng.

### 5.4. Quyền phải được thử trên đúng phiên

| Danh tính người xem | R1/C1 | R2/C2 | Điều không được suy ra |
|---|---|---|---|
| U-A, chỉ A/1000 | J01/J02/J05, ba khóa, 130 | Sáu khóa A, 190 | Có quyền xem B vì cần đối chiếu tổng chung |
| U-B, chỉ B/2000 | J03/J04, hai khóa, 220 | J03/J04/J07, ba khóa, 245 | Được xem raw của công ty A |
| U-AB, được A+B | Năm khóa, 350 | Chín khóa, 435 | Có quyền quản trị pipeline hoặc sửa credential |
| U-0, không được phạm vi | Không có quyền chi tiết/tổng hợp theo contract | Không có quyền chi tiết/tổng hợp theo contract | Kết quả rỗng do kỹ thuật là đã thử thành công từ chối quyền |

Thu nhận rộng hơn một người xem có thể là thiết kế hợp lệ, nhưng phải có kiểm soát truy cập đích/raw/export tương ứng. Không dùng quyền của tài khoản kỹ thuật để nghiệm thu U-A. Khi người dùng chỉ có quyền A, số kỳ vọng R1 là 130, không phải 350 với phần B bị giấu trong bảng.

Lưu bằng chứng quyền ở nơi người nhận được phép xem. Nhật ký xử lý không cần mật khẩu, token, cookie hoặc bản export ngoài phạm vi. Nếu phải gửi hồ sơ cho nhóm khác, chỉ cung cấp định danh và thông tin tối thiểu đã được phép chia sẻ.

## 6. Xử lý ngoại lệ và tái công bố có giới hạn

### 6.1. Chưa đủ ở giờ chốt

Ba lựa chọn có thể được doanh nghiệp quy định: giữ phiên trước, cho xem ứng viên gắn nhãn chưa đủ hoặc hoãn phát hành. Chọn lựa nào cũng phải làm rõ phạm vi và không biến ứng viên thành số đã chứng nhận.

Trong fixture, lúc 00:15 chỉ có ứng viên R1 310. Nếu cho phép xem chẩn đoán, nhãn phải nói C1 chưa đủ, thiếu J04/J05 trong hồ sơ được phép, không phải “doanh thu tháng 6 cuối cùng 310”. Một số người xem không được phép biết khóa ngoài công ty của họ; nhãn công khai chỉ cần nêu phiên chưa đủ và phạm vi được xem.

Một giá trị thiếu chưa biết không được thay bằng 0. Khi chưa có ảnh nguồn hoặc bằng chứng liên tục, thậm chí danh sách thiếu còn chưa xác định đầy đủ. Đừng tuyên bố “còn đúng hai dòng” chỉ từ việc hiện có ba dòng, trừ khi đã có nguồn kiểm soát như fixture.

### 6.2. Nguồn ghi chứng từ cũ sau thời gian chờ

J07/J08 thuộc tháng 6 nhưng xuất hiện sau C1. Theo contract của bài, đưa chúng vào R2 và giải thích cầu nối +85; không quay lại sửa bytes của R1. Nếu quy trình thực tế yêu cầu tái trình bày kỳ cũ, cần phiên, lý do và người phê duyệt tương ứng.

Không đẩy dòng sang tháng 7 chỉ vì nó được nhập trong tháng 7. Ngược lại, J06 có PostingDate tháng 7 không được kéo về tháng 6 để bù một số thiếu. ArrivalAt/SourceConfirmedAt chỉ giúp giải thích thời gian, không đổi ý nghĩa của trường xác định kỳ.

### 6.3. Vùng overlap vẫn không tìm thấy một thay đổi

Kiểm tra trường delta có được nguồn cập nhật, độ chính xác/zone, semantics của filter và khả năng giữ lịch sử. Một vùng đọc lại dựa trên ngày hạch toán không tìm được mọi chỉnh sửa của một chứng từ rất cũ nếu chính sách chỉ quét vài ngày gần nhất.

Đừng cứ tăng lookback đến khi số ròng tình cờ khớp. Phải định lượng phạm vi còn rủi ro, khả năng đọc được và chi phí; chọn full đối soát, snapshot được hỗ trợ hoặc một nguồn thay đổi tốt hơn nếu cần. Mọi phương án phải giữ được khóa, quyền và không làm mất baseline đang công bố.

### 6.4. Không còn dữ liệu delta để tiếp tục

Nếu lịch sử thay đổi cần thiết không còn trong cơ chế nguồn, một timestamp mới không khôi phục đoạn bị mất. Chặn khẳng định đầy đủ, giữ phiên đã công bố, làm kế hoạch tái khởi tạo và đối chiếu cùng biên theo thủ tục của nguồn/consumer.

Tách rõ “không có thay đổi mới” với “không còn lịch sử để biết đã bỏ gì”. Hai trạng thái có thể đều trả 0 dòng nhưng có rủi ro hoàn toàn khác. Không reset watermark hay xóa hàng đợi như bước xử lý mặc định.

### 6.5. Chỉ một tầng trong chuỗi còn cũ

Nếu raw và model đã đúng C1/350 nhưng SAC import còn trỏ ứng viên cũ/310, không chạy lại extraction vô hạn. Kiểm tra job import, model, version và bộ lọc tại tầng tiêu thụ; giữ bằng chứng cùng danh tính. Sau refresh theo quy trình, thử lại tổng, drill-down và export cùng phiên.

Một lần bấm refresh giao diện có thể không đồng nghĩa chạy lại import model. Ngược lại, một job import mới thành công cũng không bảo đảm nguồn nó đọc đã bắt kịp C1. Cổng đầu-cuối cần cả hai phía.

## 7. Bộ kiểm thử cho cửa sổ chốt số

Mỗi hàng dưới đây là một ca độc lập nếu không ghi quan hệ tiếp nối. Không cộng delta của các ca để tạo một “tổng lỗi chung”. Số kỳ vọng đều từ fixture và contract của bài, không phải cam kết về mọi hệ thống SAP.

| Ca | Điều kiện hoặc thay đổi | Kết quả phải chứng minh |
|---|---|---|
| T01 | Dựng C1 đúng nguồn/kỳ | Năm khóa, A130/B220, ròng 350, dương 420/âm−70 |
| T02 | Candidate đúng C1 lúc 00:15 | Ba khóa/310, thiếu J04/J05; HOLD phát hành |
| T03 | Bỏ biên C1 lúc 00:15 | Bốn khóa/335; phát hiện J07 ngoài C1, không coi gần số là đúng |
| T04 | Thấy max position106 nhưng thiếu104/105 | Không chứng nhận liên tục tới 106 bằng MAX |
| T05 | Nạp được J04 lúc 00:17, J05 chưa tới | C1 bốn khóa/380, A160/B220; vẫn thiếu dòng âm và HOLD |
| T06 | Nhận/apply đủ C1 lúc 00:23 | Năm khóa/350; có cả J05−30, C1 không đổi |
| T07 | Công bố R1 lúc 00:24 | Ghi trễ 9 phút, không lùi PublishedAt hoặc dời SourceBoundary |
| T08 | Đã có J07/J08 raw nhưng người xem chọn R1 | Vẫn năm khóa/350; C1 được tái hiện đúng |
| T09 | C2 chỉ đủ tới 107 | Bảy khóa/435; FAIL thiếu cặp J09/J10 dù ròng đúng |
| T10 | C2 đủ 109 | Chín khóa, A190/B245, 520/−85/435 |
| T11 | Lọc mọi amount âm ở C1 | Ba khóa/420, không phải 350; FAIL quy tắc nghiệp vụ |
| T12 | Lọc mọi amount âm ở C2 | Sáu khóa/520, không phải435; FAIL dù tile có vẻ tăng |
| T13 | Lấy ArrivalDate làm kỳ | J04/J05 và các dòng tới sau bị xếp sai; đối chiếu tập khóa theo PostingDate |
| T14 | Trộn J06 vào C1 vì đã có trước biên | Sáu khóa/440; phát hiện ngày tháng 7 ngoài phạm vi |
| T15 | Nhận lại đúng tập C1 trên đích hiện trạng | Vẫn năm khóa/350; không thành mười dòng/700 |
| T16 | Model C1 đúng nhưng SAC còn candidate cũ | Không ký đầu-cuối; sửa tầng tiêu thụ rồi so 350 và năm khóa |
| T17 | U-A/U-B/U-AB/U-0 đọc R1 và R2 | Đúng ma trận quyền, bao gồm export và đường truy cập được thiết kế |
| T18 | Chưa chứng minh baseline/retention/biên nguồn | HOLD hoặc BLOCKED có lý do; không lấy0 dòng làm PASS đầy đủ |
| T19 | Mở lại R1 sau khi R2 đã phát hành | R1 vẫn350 với manifest cũ; R2 vẫn435 và bridge+85 |
| T20 | Nguồn kiểm soát và candidate khác contract/zone | Không so tổng trực tiếp; căn lại cùng điều kiện trước kết luận |

Ở T05, công bố 380 để “chờ dòng âm sửa sau” sẽ cho người dùng một số biết chắc chưa đủ. Ở T09, công bố 435 chỉ vì đúng tổng sẽ bỏ mất hai chứng từ. Hai ca này kiểm hai kiểu sai trái ngược: tổng lệch dễ thấy và tổng đúng gây yên tâm giả.

Khi đưa vào kiểm thử SAP thật, thêm ca update/delete/ảnh cũ nếu nguồn có khả năng đó, ca schema đổi và ca lỗi ở từng tầng. Đừng tự xóa một bút toán đã hạch toán để tạo ca delete; dùng đối tượng thử và thủ tục được phép hoặc mô phỏng raw event đúng hợp đồng.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả hoặc bằng chứng phản bác | Cách sửa có kiểm chứng |
|---|---|---|
| Chỉ hỏi “dữ liệu tới hôm nào” | Không biết đang nói PostingDate, nguồn hay published | Ghi ba cửa sổ, từng boundary và phiên tiêu thụ |
| Lấy ngày hạch toán lớn nhất làm delta pointer | Chứng từ tháng 6 ghi ngày1/7 có thể bị bỏ qua | Dùng delta mechanism được hỗ trợ; giữ PostingDate cho kỳ |
| Dùng max token/raw timestamp làm chứng nhận đủ | J07 đã tới trong khi J04/J05 chưa tới | Dùng bằng chứng liên tục native và count/khóa đúng biên |
| Dời biên C1 mỗi khi job chạy chậm | R1 phụ thuộc thứ tự truyền, không còn tái tạo | Giữ C1; báo trễ công bố hoặc tạo phiên nguồn mới |
| Nạp thêm phần ròng +40 thay hai dòng thiếu | Theo công ty và chứng từ vẫn sai | Khôi phục J04/J05 theo khóa/semantics, so lại đầy đủ |
| Bỏ amount âm để tránh giảm số | C1 lên 420, mất điều chỉnh hợp lệ | Giữ dấu; phân biệt reversal/credit với delete image |
| Cho J07 chen C1 vì nó tới trước J05 | Candidate 335 trộn biên và vẫn thiếu dòng | Áp contract C1 riêng với staging liên tục |
| Cho qua R2 vì ròng 435 khớp | Thiếu cặp ±15 vẫn cùng tổng | So 9 khóa, dương 520/âm−85 và amount từng khóa |
| Append phần overlap hoặc full snapshot | Có thể nhân tiền khi retry | Áp dụng theo khóa/sự kiện và semantics, thử replay |
| Tăng safety interval tùy tiện trên mọi tuyến | Có thể sai cấu hình, tăng tải mà vẫn bỏ dòng | Xác minh đúng cơ chế/release, đo độ trễ và độ bao phủ |
| Reset pointer để xóa lỗi monitor | Mất căn cứ tiếp tục, có thể bỏ hoặc lặp đoạn | Giữ log; chọn quy trình phục hồi/tái khởi tạo được duyệt |
| Gán0 cho phần chưa nhận | Số tạm bị hiểu là số đầy đủ | Trạng thái HOLD/chưa đủ và giữ phiên hợp lệ trước |
| Sửa PublishedAt về giờ dự kiến | Che SLA và mất dấu vết xử lý | Giữ giờ thực, boundary nguồn và nguyên nhân trễ riêng |
| Dùng admin để thử mọi người xem | Có thể bỏ sót lộ dữ liệu ở raw/export | Thử từng danh tính với oracle đúng phạm vi |
| Refresh SAC rồi kết luận nguồn đã mới | Tầng import mới vẫn có thể đọc nguồn cũ | Kiểm phiên đầu-cuối, không dùng giờ refresh thay boundary |
| Dùng bảng hiện tại làm expected của R1 | Kết quả “khớp” với chính dữ liệu đã đổi | Giữ ảnh nguồn/historical evidence đủ tái tạo C1 |

## Bài thực hành

Các bài độc lập, dùng đơn vị triệu VND và contract C1/C2 của ví dụ. Khi không nói khác, khóa và quyền giữ nguyên, không có tỷ giá hoặc thuế.

### Bài 1 — Hai kiểu muộn trong cùng một ứng viên

Lúc 00:15, staging có J01/J02/J03/J06/J07. Nguồn kiểm soát C1 có các dòng qua vị trí 105 như bảng.

1. Tính ứng viên tháng 6 nếu giữ đúng C1, rồi tính nếu chỉ lọc tháng 6 mà bỏ biên.
2. Nêu hai khóa pipeline còn thiếu của C1 và dòng đã đến nhưng không thuộc C1.
3. Phân bổ delta theo A/B, không chỉ theo tổng; viết một điều kiện chặn công bố.

### Bài 2 — Dòng âm tới sau không phải lỗi cần bỏ

Sau 00:17 đã có J04 nhưng J05 chưa đến. Một người đề nghị công bố C1 ở 380 rồi bỏ các dòng âm tới muộn để tránh “dao động”.

1. Tính count và số theo công ty của candidate này.
2. Vì sao quy tắc mới làm đổi định nghĩa chỉ tiêu?
3. Viết điều kiện retest sau khi J05 tới, có tập khóa, tổng theo dấu và replay.

### Bài 3 — Ròng bằng nhau nhưng chưa đủ C2

Một candidate dùng đúng tháng 6 và chỉ có dữ liệu qua 107. R2 yêu cầu C2/109.

1. Tính count, dương, âm và ròng của candidate; so với R2 đủ.
2. Chỉ ra hai khóa thiếu và giải thích vì sao một kiểm tra net-only không bắt được.
3. Nêu một test không dựa vào net và cách kết luận trước khi có đủ bằng chứng liên tục.

### Bài 4 — Cầu nối không cộng nhầm hai lý do

Ứng viên R1 lúc 00:15 là 310. R1 phát hành lúc 00:24 là 350/C1. R2 đủ C2 là 435.

1. Lập hai đoạn bridge theo số tiền và khóa đóng góp.
2. Có nên nói “R1 tăng 85 vì pipeline sửa hai dòng” không?
3. Tính mức trễ R1, giữ những timestamp/boundary nào khi bàn giao?

### Bài 5 — Overlap, tiêu thụ và quyền

Ba tình huống độc lập:

- A: Khi phục hồi, đích append trọn năm dòng C1 vào bản hiện trạng vốn đã đủ C1.
- B: Bảng model đúng R1/350 nhưng bản import SAC của U-A vẫn hiển thị 160 với J01/J02.
- C: U-B đọc R2; hệ thống trả 245 nhưng drill-down kèm các khóa công ty A và giấu amount của chúng.

Với mỗi tình huống, chỉ ra số/khóa kỳ vọng, tầng cần điều tra và điều kiện nghiệm thu lại. Không đề xuất tăng quyền hoặc thêm khoản bù.

### Bài 6 — Giới hạn của một vùng đọc lại

Một nguồn khác dùng trường thay đổi có độ chính xác tới giây, nhưng dự án chưa chứng minh trường ấy được cập nhật khi sửa chứng từ cũ. Tác vụ luôn đọc lại 15 phút và query trả 0 dòng. Người vận hành muốn ghi “đã đủ tới hiện tại” và reset pointer để bắt đầu sạch.

1. Thiếu những bằng chứng nào để kết luận đầy đủ?
2. Vì sao 15 phút và 0 dòng không tự tạo một cam kết?
3. Viết quyết định HOLD/BLOCKED có hướng xử lý và dữ liệu cần giữ, không hướng dẫn thao tác reset token thật.

## Gợi ý đáp án và cách tự đối chiếu

<details>
<summary>Đáp án sáu bài thực hành</summary>

**Bài 1.** Giữ C1: J01/J02/J03, ba khóa, A160/B150, tổng 310. Bỏ biên: thêm J07, bốn khóa, A160/B175, tổng 335. J06 thuộc tháng 7 nên bị loại ở cả hai. Thiếu C1 là J04+70/J05−30; J07+25 ở sau C1. Với candidate đúng biên, đích trừ nguồn của A=+30, B=−70, toàn bộ=−40. GWT mẫu: Given C1 có năm khóa với A130/B220, When đánh giá candidate tại 00:15, Then HOLD vì thiếu J04/J05, không cho phép J07 bù chênh lệch và giữ nguyên C1.

**Bài 2.** Bốn khóa, A160/B220, tổng 380, dương 420/âm−40. Bỏ dòng âm đến muộn làm mất J05 và đổi measure có dấu, không phải sửa thời gian. Retest: J01–J05 đúng năm khóa; A130/B220, dương 420/âm−70, net 350; nhận lại phạm vi không tạo bản sao vật lý thứ hai của cùng khóa hay đổi amount; J06/J07 không lọt C1. Chỉ ký sau bằng chứng đã áp dụng, không chỉ sau khi staging nhận.

**Bài 3.** Tới 107: bảy khóa, dương 505, âm−70, net 435. C2 đủ: chín khóa, dương 520, âm−85, net 435. Thiếu J09+15/J10−15; hai chênh triệt tiêu ở net. So tập khóa hoặc count và tổng dương/âm sẽ bắt lỗi. Nếu chưa chứng minh liên tục tới 109, HOLD completeness; có thể đã biết FAIL tập khóa qua oracle nhưng chưa được tự suy mọi đoạn khác đều đúng. Không bỏ cặp đảo chỉ để khớp count mong muốn khác.

**Bài 4.** 310→350 là J04+70/J05−30, net+40: khôi phục pipeline so với cùng C1. 350→435 là J07+25/J08+60/J09+15/J10−15, net+85: mở biên nguồn sang C2. Câu đề nghị sai vì hai dòng pipeline chỉ giải thích +40 và không biến R1 đủ C1 thành R2 đủ C2. Trễ R1=00:24−00:15=9 phút. Giữ business period, C1/105, thời điểm xác minh đủ, PublishedAt 00:24, hạn 00:15 và lý do trễ; R2 có C2/109, manifest và bridge riêng.

**Bài 5.** A: append sai tạo 10 dòng vật lý, 5 khóa phân biệt, 700. Điều tra cách áp dụng/replay tại đích, không đổi tiền nguồn; retest hiện trạng 5 dòng/5 khóa/350, mỗi khóa một amount hợp lệ. B: U-A kỳ vọng 3 khóa J01/J02/J05 và 130, không phải 350 của A+B. Điều tra import/model/version/filter, chạy lại tầng tiêu thụ theo quy trình rồi thử bảng, tổng và export đúng C1/quyền. C: 245 đúng net của B nhưng vẫn lộ khóa A; FAIL quyền. Kỳ vọng đúng 3 khóa B J03/J04/J07 và 245, không có dữ liệu A qua drill-down/export/raw được phép thử. Cần sửa kiểm soát quyền hiệu lực, không chỉ ẩn amount giao diện.

**Bài 6.** Cần bằng chứng về semantics delta field, khả năng cập nhật của các loại thay đổi, precision/zone, baseline, biên đã áp dụng và continuity/retention của tuyến, cùng nguồn đối chiếu độc lập. Không biết giới hạn muộn thực tế thì 15 phút có thể bỏ chứng từ cũ hoặc sửa đổi không đẩy timestamp; 0 dòng có thể là không đổi, bị lọc, sai quyền hoặc mất đoạn. Quyết định mẫu: HOLD xác nhận đầy đủ, giữ phiên đã công bố và log/contract/bằng chứng hiện có, không reset pointer; xác minh metadata và ca sửa chứng từ cũ trong môi trường thử, đối chiếu phạm vi có kiểm soát, đánh giá tuyến hoặc kế hoạch tái khởi tạo được hỗ trợ nếu không khôi phục được. Không ghi PASS đến hiện tại khi chưa có chứng cứ.

</details>

## Câu hỏi tự kiểm tra

1. PostingDate, SourceConfirmedAt, ReceivedAt, AppliedAt và PublishedAt trả lời những câu hỏi khác nhau thế nào?
2. Vì sao J07 đã tới trước J05 nhưng không được đưa vào R1/C1?
3. Khi nào một lower safety interval có thể hữu ích, và vì sao không áp tham số ấy cho mọi đường SAP?
4. Có thể lấy max position của raw làm mốc hoàn tất nếu còn partition hoặc khóa chưa đủ không?
5. Giữ R1 bất biến đòi hỏi điều gì ngoài việc lưu một ảnh chụp tổng 350?
6. Trạng thái Active hoặc một job import hoàn tất chứng minh được và chưa chứng minh được gì?
7. Vì sao dữ liệu đúng cho U-AB không thay thế kiểm thử của U-A/U-B/U-0?

<details>
<summary>Gợi ý trả lời câu hỏi tự kiểm tra</summary>

1. PostingDate gán kỳ nghiệp vụ; SourceConfirmedAt gắn trạng thái thay đổi tại nguồn; ReceivedAt là lúc tầng nhận thấy dữ liệu; AppliedAt là lúc phần đích được áp dụng bền vững theo thiết kế; PublishedAt là giờ phát hành phiên. Tên thật và cách đo cần xác minh theo tuyến, không tự đồng nhất chúng.
2. R1 nhận thay đổi tới C1/105. J07 ở 106 và thuộc phiên sau; thứ tự truyền không đổi biên nguồn. J05 ở 105 nên vẫn phải chờ/nạp bù dù tới chậm hơn.
3. Khi đúng cơ chế có hỗ trợ đọc lại vùng an toàn để bao phủ độ trễ timestamp/khả dụng và cách xử lý dòng lặp đã được thiết kế. ODP-managed CDS, BW-local generic delta và replication flow không phải cùng một cơ chế, cần tài liệu đúng release/tuyến.
4. Không. Max chỉ phản ánh phần đã thấy trong cách biểu diễn đó; phải dùng bằng chứng liên tục/áp dụng của chính nguồn–consumer và các kiểm soát tập. Với nhiều object, token còn có thể không so sánh được với nhau.
5. Cần dữ liệu hoặc lịch sử đủ tái tạo đúng tập khóa/amount, contract, quyền và biên; model/manifest nhận diện được. Ảnh 350 không phát hiện cùng tổng nhưng sai dòng hoặc thay đổi tập sau này.
6. Active có thể là trạng thái chạy dài hạn theo setting; job import hoàn tất chứng minh một lượt xử lý theo cấu hình đã kết thúc. Cả hai không tự chứng minh đã nhận đủ C1/C2, đủ mọi object, đúng semantics, đúng quyền hay đúng phiên tiêu thụ.
7. Các danh tính có phạm vi khác nhau. U-A R1=130, U-B=220, U-AB=350, U-0 không được đọc theo contract; quyền phải đúng cả tổng, khóa, drill-down và export. Không dùng tổng rộng của tài khoản kỹ thuật làm oracle cho người chỉ có quyền hẹp.

</details>

## Checklist nghiệm thu xử lý dữ liệu đến muộn

- [ ] Measure, dấu, khóa đầy đủ và phạm vi nguồn được chốt trước khi tính số.
- [ ] Kỳ nghiệp vụ dùng đúng vai trò ngày/lịch và hai biên, không lấy ngày đến thay ngày hạch toán.
- [ ] Biên nguồn được nhận diện bằng bằng chứng có thẩm quyền, không bịa một token chung.
- [ ] Hạn công bố và thời gian chờ không bị trộn với biên nguồn của phiên.
- [ ] Phân loại được thiếu của cùng biên với thay đổi nguồn sau biên.
- [ ] Cơ chế delta/overlap/phục hồi được kiểm chứng đúng source–consumer–mode và release.
- [ ] Không tự reset pointer/queue hoặc thay công thức để làm mất cảnh báo.
- [ ] Nhận, áp dụng bền vững và công bố có bằng chứng riêng; không nâng mốc qua đoạn thiếu.
- [ ] Tập khóa, amount từng khóa, công ty, mã tiền và tổng theo dấu đều được đối chiếu.
- [ ] Có ca thiếu dòng âm và ca thiếu cặp triệt tiêu mà net không đổi.
- [ ] Replay không nhân dòng/tiền theo semantics đích đã chọn.
- [ ] Phiên R1 vẫn tái tạo đúng sau khi R2 được công bố; không chỉ giữ một ảnh tổng.
- [ ] Bridge có đúng khóa đóng góp và không cộng lại phần khôi phục candidate lỗi.
- [ ] Bằng chứng tầng tiêu thụ xác định đúng model/import/live, phiên và bộ lọc.
- [ ] Quyền được thử theo danh tính trên tổng, chi tiết và export, không dùng admin thay người xem.
- [ ] Ngoại lệ giữ trạng thái chưa đủ/hoãn rõ ràng; không thay dòng chưa biết bằng 0.
- [ ] PublishedAt, giờ kiểm tra và mức trễ là thời điểm thực, có zone/độ chính xác.
- [ ] Hồ sơ ghi rõ PASS fixture, phần runtime chưa thử, người xác nhận và giới hạn của chữ ký.

## Tài liệu tham khảo

Các tài liệu dưới đây hỗ trợ xác minh khả năng sản phẩm trong phạm vi tương ứng. Chọn đúng edition, release, object và tuyến sử dụng; số tiền, mốc C1/C2, schema kiểm soát, mã giả và các ca của bài là thiết kế học tập độc lập. Không dùng một hướng dẫn BW-local để suy toàn bộ hành vi ODP hoặc Datasphere.

1. [SAP Help — Select Source and Target Connections for Replication Flows](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/10891192186c4920b08939a7b46adc79.html): xác minh tổ hợp nguồn, đích và load type trước khi cam kết cập nhật.
2. [SAP Help — Configure the Run Settings of a Replication Flow](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/3f5ba0c5ae3944c1b7279bb989a2a5b5.html): lựa chọn load/run, interval và scheduling; đối chiếu phiên bản đang triển khai.
3. [SAP Help — Monitoring Flows](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/b661ea0766a24c7d839df950330a89fd.html): trạng thái, chi tiết lần chạy và metrics, không thay thế oracle nghiệp vụ.
4. [SAP Help — Working With Existing Replication Flow Runs](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/da62e1ee746448e8bc043e1be4377cbe.html): phân biệt thao tác giữ/khởi tạo trạng thái theo kiểu chạy, pause/resume và các lựa chọn stop hiện hành.
5. [SAP Help — Using Generic BW Deltas](https://help.sap.com/docs/SAP_BW4HANA/c785be6ce177492a825d45527a2a389d/cc3c3473cd93460b9ed506e7f25cd3a7.html): generic BW delta và safety interval trong phạm vi DataSource được tài liệu nêu.
6. [SAP Learning — Loading Data Using ABAP CDS Views](https://learning.sap.com/courses/implementing-data-provisioning-in-sap-bw-4hana/loading-data-using-abap-cds-views): phân biệt BW-local, CDS generic delta và CDC; lưu ý delta field, độ trễ ghi nhận và vùng an toàn.
7. [SAP Help — Update and Schedule Models, SAP Analytics Cloud](https://help.sap.com/docs/SAP_ANALYTICS_CLOUD/00f68c2e08b941f081002fd3691d86a7/6aa6a99d4eb5467896c4fd47bc9c7642.html): công việc cập nhật/import model là một chặng cần theo dõi riêng khi thiết kế báo cáo dùng dữ liệu nhập.
