# Lập quan hệ phụ thuộc giữa các công việc và kiểm tra ảnh hưởng khi trễ mốc bàn giao

## 1. Mục tiêu và phạm vi

Trong SAP_FUNCTIONAL, lập tiến độ phải giúp giải thích được một thay đổi vận hành sẽ ảnh hưởng thế nào đến bàn giao, nghiệm thu và chứng từ giữa các phân hệ. Bài này thuộc chương **Quản lý dự án SAP PS**, tập trung vào ba việc:

- Chuyển một điều kiện nghiệp vụ thành quan hệ giữa các công việc đúng đối tượng.
- Tính lại tiến độ và tìm đường truyền của chậm trễ, thay vì kéo từng thanh lịch bằng tay.
- Phân biệt ngày dự kiến, hoàn thành công việc, duyệt giờ, khách nghiệm thu và ngày lập hóa đơn.

Phần thao tác hướng tới **SAP PS với WBS và network activities** trong SAP ERP hoặc SAP S/4HANA có triển khai chức năng tương ứng. Tên màn hình và trường phụ thuộc phiên bản, cấu hình và quyền. Không mặc định mọi ứng dụng quản lý dự án trên SAP S/4HANA Cloud Public Edition có giao diện hoặc khả năng giống PS cổ điển.

Các bước dưới đây là hướng dẫn cho bản sao thực hành. Không thực hiện trên dự án vận hành, không phát hành hóa đơn hay ghi bút toán chỉ để thử lịch. Nếu không có hệ thống, dùng bảng tính tiến độ và nhật ký kiểm thử, ghi rõ đó là mô phỏng ngoài SAP.

## 2. Chọn đúng đối tượng trước khi nối quan hệ

SAP mô tả network bằng các activity và relationship để biểu diễn trình tự cùng các phụ thuộc. Activity mang thông tin như thời lượng, ngày bắt đầu, kết thúc và nguồn lực. Quan hệ chỉ rõ activity nào đi trước, activity nào đi sau. Xem [SAP Help: What is a Network?](https://help.sap.com/docs/SAP_ERP_SPV/5ecdd9085d344e6693e65fc60c3b5b0f/29d4b65334e6b54ce10000000a174cb4.html?locale=en-US&state=PRODUCTION&version=6.18.24).

Khi thiết kế bài thực hành, dùng các vai trò sau:

| Đối tượng | Vai trò trong mô hình bài học | Kiểm tra cần làm |
|---|---|---|
| Project definition | Bao phạm vi PS-07 | Đúng dự án, lịch và trách nhiệm quản lý |
| WBS element | Tách phạm vi tư vấn WBS-10 và triển khai WBS-20 | Activity được gán đúng WBS; không trộn chi phí |
| Network activity | Đơn vị công việc để đặt quan hệ thời gian | Có mã, thời lượng, người phụ trách và điều kiện hoàn thành |
| Milestone | Đánh dấu sự kiện bàn giao hoặc nghiệm thu cần theo dõi | Phân biệt ngày kế hoạch, dự báo và thực tế |
| Chứng từ nghiệp vụ | Bằng chứng như TS-20R, AC-06, AC-07 | Ngày và nội dung có thực sự chứng minh đã qua cổng kiểm soát không |

**Cây WBS không tự diễn đạt đầy đủ thứ tự thực hiện.** Đặt WBS-10 ở trên WBS-20 trong cây hoặc dùng mã số tăng dần chưa chứng minh đã có quan hệ thời gian. Trong mô hình này, quan hệ được đặt giữa activity đại diện cho các bước cần kiểm soát. Milestone gắn với bước thích hợp để báo cáo sự kiện; không giả định có thể nối trực tiếp mọi milestone như một activity.

Một mốc có ngày dự kiến đẹp không chứng minh khách đã ký nghiệm thu. Nếu mô hình cần ngăn thực hiện bước sau khi chưa có phê duyệt, phải thiết kế thêm kiểm soát nghiệp vụ phù hợp. Quan hệ lịch chỉ phục vụ tính ngày, không tự thay thế quyền phê duyệt, trạng thái hồ sơ hoặc kiểm soát lập hóa đơn.

## 3. Bốn loại quan hệ và cách chọn

Gọi A là công việc trước và B là công việc sau:

| Loại | Hai đầu được liên kết | Cách đọc với khoảng cách bằng 0 |
|---|---|---|
| FS, Finish–Start | Kết thúc A → Bắt đầu B | B bắt đầu sau khi A kết thúc |
| SS, Start–Start | Bắt đầu A → Bắt đầu B | B không bắt đầu trước A; hai việc có thể chạy song song |
| FF, Finish–Finish | Kết thúc A → Kết thúc B | B không kết thúc trước A |
| SF, Start–Finish | Bắt đầu A → Kết thúc B | B không kết thúc trước khi A bắt đầu; ít gặp |

Các loại trên được SAP định nghĩa trong [What is a Network?](https://help.sap.com/docs/SAP_ERP_SPV/5ecdd9085d344e6693e65fc60c3b5b0f/29d4b65334e6b54ce10000000a174cb4.html?locale=en-US&state=PRODUCTION&version=6.18.24). Quan hệ nêu điều kiện tối thiểu giữa hai đầu thời gian, không bảo đảm hai ngày sẽ trùng nhau khi còn quan hệ khác, lịch nghỉ hoặc ràng buộc.

### 3.1. Bắt đầu bằng câu hỏi nghiệp vụ

- “Phải ký nhận kết quả tư vấn rồi mới mở bước nghiệm thu triển khai”: chọn quan hệ tới **bước nghiệm thu triển khai**.
- “Có thể triển khai trước, nhưng không được nghiệm thu trước tư vấn”: không đặt FS từ nghiệm thu tư vấn tới toàn bộ công việc triển khai.
- “Có thể soạn hồ sơ khi đang làm triển khai, nhưng hồ sơ cuối phải bao gồm kết quả triển khai”: cân nhắc FF nếu chỉ ràng buộc kết thúc; kiểm tra riêng điều kiện được phép bắt đầu.

Một FS sai có thể khiến mô hình kết luận dữ liệu thực tế không hợp lệ, trong khi lỗi nằm ở việc người thiết kế hiểu quá rộng điều kiện hợp đồng.

### 3.2. Khoảng cách thời gian, thời lượng và thời hạn

Tách ba khái niệm:

- **Thời lượng activity:** cần bao lâu để hoàn thành bước đó.
- **Khoảng cách quan hệ:** cần chờ hoặc cho phép chồng lấn bao lâu giữa hai đầu liên kết, nếu chức năng triển khai hỗ trợ.
- **Ràng buộc ngày:** không được bắt đầu trước ngày nào, hoặc không được kết thúc sau ngày nào.

Nếu cần chờ khách xem xét hai ngày, nên biểu diễn thành activity “Khách xem xét” khi cần giao người theo dõi, bằng chứng và cảnh báo. Đừng giấu toàn bộ công việc chờ trong khoảng cách quan hệ rồi không biết ai chịu trách nhiệm.

Phải kiểm tra đơn vị và lịch khi nhập khoảng cách. Không mặc định “1 ngày” luôn là 24 giờ hay một ngày làm việc giống nhau trên mọi đối tượng. Không dùng khoảng cách âm để lách điều kiện nghiệm thu.

SAP cho phép ràng buộc ngày bắt đầu và kết thúc, gồm dạng bắt buộc vào ngày cụ thể, không trước hoặc không sau. Các ràng buộc được xét khi lập lịch. Xem [SAP Help: Time Constraints](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/4dd8cb7b1c484b4b93af84d00f60fdb8/1573b65334e6b54ce10000000a174cb4.html). Chỉ cố định ngày khi có lý do thật; cố định hàng loạt có thể che mất đường truyền chậm trễ.

## 4. Đọc kết quả lập lịch

SAP network scheduling tính ngày sớm nhất, muộn nhất, nhu cầu năng lực và phần thời gian dự trữ. Bộ ngày basic hoặc forecast được chọn cho lần lập lịch; việc tự tính lại khi lưu phụ thuộc thiết lập. Vì vậy, sửa thời lượng rồi nhìn lại màn hình cũ chưa đủ để kết luận tiến độ đã cập nhật. Xem [SAP Help: Network Scheduling](https://help.sap.com/docs/SAP_ERP/5ecdd9085d344e6693e65fc60c3b5b0f/0673b65334e6b54ce10000000a174cb4.html).

Trong bài thực hành, luôn ghi:

| Nhóm ngày | Cách dùng |
|---|---|
| Mốc gốc đã được duyệt | Căn cứ so độ lệch; lưu ảnh chụp hoặc phiên bản trước thay đổi |
| Ngày dự báo mới | Kết quả sau khi cập nhật dữ kiện và tính lại |
| Ngày thực tế | Bằng chứng đã xảy ra; không sửa để làm lịch đẹp |
| Ngày cam kết hợp đồng | Mốc cần đánh giá nguy cơ vi phạm; không tự đổi theo dự báo |

Ngày basic không mặc nhiên là một baseline bất biến được khóa. Nhóm triển khai phải quy định cách giữ mốc gốc và ai được đổi. Với công việc đã làm, cập nhật thực tế và phần còn lại theo quy trình hệ thống; không biến việc đã hoàn thành thành việc chưa bắt đầu chỉ để áp dụng một giả định mới.

### 4.1. Dự trữ và đường găng

- **Total float:** khoảng có thể dịch chuyển so với ngày sớm mà chưa ảnh hưởng giới hạn muộn liên quan hoặc ngày kết thúc cơ sở của network.
- **Free float:** khoảng có thể dịch chuyển mà chưa ảnh hưởng ngày sớm của công việc kế tiếp.
- SAP nhận diện activity critical theo **total float nhỏ nhất**; khi lịch có ràng buộc, giá trị này có thể âm. Không chỉ lọc đúng bằng 0 rồi bỏ qua hoạt động âm.

Định nghĩa và cách diễn giải được trình bày tại [SAP Help: Floats](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/4dd8cb7b1c484b4b93af84d00f60fdb8/1e73b65334e6b54ce10000000a174cb4.html).

Một việc trễ hai ngày chưa chắc làm bàn giao trễ hai ngày. Phải xét dự trữ, nhánh hội tụ, lịch làm việc, ràng buộc và nguồn lực. Sau mỗi thay đổi lớn, đường găng có thể chuyển sang nhánh khác.

## 5. Quy trình thiết lập và kiểm chứng trên bản sao

Có thể dùng **Project Builder, CJ20N** nếu hệ thống đã cung cấp và người học có quyền. SAP liệt kê CJ20N cho việc kiểm tra dự án và network trong tài liệu [PS – Network](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/29193bf0ebdd4583930b2176cb993268/3dd0b232840140ad83db99c881f02f78.html). Không coi tên nút hoặc đường dẫn menu dưới đây là giống nhau ở mọi phiên bản.

### Bước 1. Chốt phạm vi và lưu điểm xuất phát

1. Dùng một bản sao hoặc simulation version được đơn vị cho phép.
2. Ghi mã dự án, network, WBS, bộ ngày, lịch, đơn vị thời gian và thời điểm chốt báo cáo.
3. Lưu danh sách activity, quan hệ, ngày dự kiến và mốc cam kết trước thử nghiệm.
4. Xác nhận bản sao không tạo yêu cầu mua, chi phí, hóa đơn hoặc bút toán thật.

Nếu không có simulation version phù hợp, dùng sơ đồ và bảng tính ngoài SAP. Không gọi bảng tính là kết quả tính của SAP.

### Bước 2. Chuẩn hóa activity và điều kiện qua cổng

Với mỗi activity, xác định rõ:

- Đầu ra bàn giao là gì?
- Ai làm, ai duyệt, ai nghiệm thu?
- Chứng từ nào chứng minh hoàn thành?
- Bước sau cần **kết quả hoàn thành**, **bắt đầu công việc**, hay chỉ **một phê duyệt**?
- Có thể làm song song phần nào?
- Thời lượng là thời gian trôi qua hay lượng công lao động?

Mười hai giờ công không mặc nhiên là thời lượng mười hai giờ liên tục của một activity. Số người, thời gian làm việc, lịch và cách tính thời lượng phải được thống nhất riêng.

### Bước 3. Tạo và rà quan hệ

Trong phần quan hệ hoặc đồ họa network của công cụ đang dùng:

1. Chọn activity trước và activity sau đúng mã.
2. Nhập loại quan hệ và khoảng cách nếu có.
3. Kiểm tra hướng mũi tên bằng một câu nghiệp vụ.
4. Rà quan hệ trùng, vòng lặp và activity bị bỏ rơi.
5. Gán milestone bàn giao vào đối tượng phù hợp, đặt mô tả chứng từ cần có.

Không tạo vòng A → B → C → A. Một activity có nhiều tiền nhiệm chỉ đủ điều kiện theo lịch khi thỏa toàn bộ các quan hệ liên quan; không chọn một tiền nhiệm thuận lợi rồi bỏ tiền nhiệm còn lại.

### Bước 4. Tính lịch và đọc nhật ký

Kiểm tra tham số lập lịch trong ứng dụng, chọn bộ ngày và thực hiện chức năng Schedule theo cấu hình. SAP mô tả cách bảo trì các tham số tại [Maintaining Data For Scheduling](https://help.sap.com/docs/SAP_ERP/5ecdd9085d344e6693e65fc60c3b5b0f/2a73b65334e6b54ce10000000a174cb4.html).

Sau tính lịch:

- Đọc lỗi, cảnh báo và trạng thái cập nhật ngày, nếu có.
- So ngày đầu và cuối network với từng activity.
- Kiểm tra các nhánh cùng hội tụ vào nghiệm thu.
- Kiểm tra lịch, ngày thực tế và các ngày cố định nếu kết quả không đổi như dự kiến.
- Với phụ thuộc sang network khác, bảo đảm phạm vi lập lịch bao phủ quan hệ cần xét; không giả định tính một network sẽ cập nhật mọi network liên quan.

SAP có chức năng lập lịch tổng thể cho các network được nối bởi quan hệ, mô tả tại [Scheduling the Overall Network](https://help.sap.com/docs/SAP_ERP_SPV/5ecdd9085d344e6693e65fc60c3b5b0f/0373b65334e6b54ce10000000a174cb4.html?locale=en-US&state=PRODUCTION&version=6.18.24).

### Bước 5. Thử một thay đổi, so và hoàn nguyên

Mỗi lượt chỉ đổi một yếu tố: ngày sẵn sàng, thời lượng còn lại, khoảng cách hoặc nguồn lực. Giữ nguyên các yếu tố khác để giải thích được nguyên nhân.

Ghi kết quả theo mẫu:

| Lượt | Thay đổi | Mốc gốc | Dự báo mới | Độ lệch | Activity gây chi phối | Biện pháp |
|---|---|---|---|---|---|---|
| T0 | Không đổi | … | … | 0 | … | Lưu điểm xuất phát |
| T1 | Một activity trễ | … | … | … | … | … |
| T2 | Thử phương án khắc phục từ T0 | … | … | … | … | … |

Không lấy kết quả T1 làm đầu vào cho T2 nếu mục tiêu là so hai phương án độc lập từ cùng điểm xuất phát.

## 6. Thực hành DV-07: phụ thuộc đúng ở cổng nghiệm thu

### 6.1. Dữ kiện cần dùng

Hợp đồng **HD-07** của **KH-07**, dự án **PS-07**, tiền VND, bỏ qua thuế:

- WBS-10 tư vấn: TS-10 ngày **25/06/2026**, 12 giờ, được duyệt đầy đủ.
- WBS-20 triển khai: TS-20 ngày **26/06**, 8 giờ thực làm; 5 giờ được duyệt, 3 giờ bị trả về vì thiếu biên bản.
- **WBS-20 chỉ được nghiệm thu sau WBS-10**. Điều kiện này không cấm mọi công việc triển khai trước ngày nghiệm thu tư vấn.
- AC-06 ngày **30/06**: khách nghiệm thu 12 giờ WBS-10 và chi hộ 600.000 đồng; hoãn toàn bộ WBS-20.
- INV-10 ngày **02/07** lập cho AC-06.
- TS-20R ngày **04/07** duyệt bổ sung đúng 3 giờ cũ của TS-20, không phát sinh thêm giờ làm hoặc chi phí.
- AC-07 và INV-20 ngày **05/07**: nghiệm thu và lập hóa đơn 8 giờ WBS-20.
- Đề nghị thêm 2 giờ chưa được duyệt không thuộc bảng giờ, không đưa vào phạm vi đã chấp thuận.

Trong bản sao lập kế hoạch, NV-07 trống 8 giờ ngày 26/06 nhưng được phân 8 giờ cho PS-07 và 3 giờ cho PS-08. Phải đổi lịch hoặc đổi người cho 3 giờ trùng trước khi chốt.

Quy ước riêng của bài: chỉ giờ được duyệt **và** được khách nghiệm thu mới tính phí, đơn giá 1.000.000 đồng/giờ. Doanh thu ghi khi nghiệm thu, hóa đơn lập sau. Chi phí nội bộ 400.000 đồng mỗi giờ thực làm, ghi ở tháng phát sinh. Các quy ước này dùng để thử đối chiếu, không phải khẳng định chính sách kế toán chung.

### 6.2. Thiết kế network đề xuất

Các mã activity dưới đây là **mã mô phỏng**, không phải chứng từ có sẵn trong dữ kiện:

| Activity | Nội dung | WBS | Tiền nhiệm và lý do |
|---|---|---|---|
| 0010 | Thực hiện tư vấn, hoàn thiện đầu ra | WBS-10 | Đầu nhánh tư vấn |
| 0020 | Hoàn tất thủ tục nghiệm thu tư vấn | WBS-10 | 0010 FS |
| 0030 | Thực hiện triển khai | WBS-20 | Không ép chờ 0020 chỉ vì điều kiện nghiệm thu |
| 0040 | Hoàn thiện hồ sơ và duyệt đủ giờ triển khai | WBS-20 | 0030 FS |
| 0050 | Thực hiện thủ tục nghiệm thu triển khai | WBS-20 | 0020 FS **và** 0040 FS |
| 0060 | Chuẩn bị lập hóa đơn triển khai | WBS-20 | 0050 FS |

Gắn milestone **M10** vào bước 0020 để theo dõi nghiệm thu WBS-10; **M20** vào bước 0050 để theo dõi nghiệm thu WBS-20. Cấu hình cách nhận ngày milestone theo hệ thống thực hành. Nếu nhập ngày thực tế thủ công, phải đính kèm hoặc tham chiếu đúng bằng chứng ký.

```mermaid
flowchart LR
    A["0010 Tư vấn"] -->|FS| B["0020 Nghiệm thu tư vấn · M10"]
    C["0030 Triển khai"] -->|FS| D["0040 Hồ sơ và duyệt giờ"]
    B -->|FS| E["0050 Nghiệm thu triển khai · M20"]
    D -->|FS| E
    E -->|FS| F["0060 Chuẩn bị hóa đơn"]
```

Ở đây nghiệm thu được mô hình hóa thành **bước thủ tục riêng**, có đầu vào là kết quả và hồ sơ đã đủ điều kiện. Hoàn thành activity 0050 phải đi kèm AC-07; ngày dự kiến bắt đầu 0050 không phải là ngày khách đã ký.

Nếu biểu diễn phê duyệt dưới dạng activity ngắn hoặc dùng bảng kiểm bên ngoài, phải ghi rõ phương pháp mô phỏng. Không gán thêm chi phí hay giờ tính phí cho các activity thủ tục chỉ vì chúng có thời lượng trên lịch.

### 6.3. Bài tập

1. Vẽ hai nhánh hội tụ vào 0050. Giải thích tại sao chỉ nối 0020 → 0050 vẫn chưa đủ.
2. Tại thời điểm chốt 30/06, điền trạng thái M10, M20, hồ sơ giờ và chứng từ nghiệm thu.
3. Tại 04/07, xác định điều kiện nào đã được giải quyết và điều kiện nào chưa được chứng minh.
4. Tại 05/07, đối chiếu ngày thực tế M20 với AC-07; kiểm tra số giờ lập INV-20.
5. Nêu cách xử lý quá tải NV-07 và bằng chứng cho thấy lịch sau điều chỉnh không còn trùng 3 giờ.
6. Đề xuất hai phương án giảm nguy cơ trễ hồ sơ mà không lùi ngày thực tế hoặc thêm giờ công giả.

Không có ngày kế hoạch bàn giao được phê duyệt trong dữ kiện gốc. Vì thế, chưa thể kết luận “trễ hợp đồng 5 ngày” chỉ vì WBS-20 được nghiệm thu ngày 05/07 thay vì 30/06. Muốn tính độ trễ, cần mốc gốc có thẩm quyền, lịch và đơn vị thời gian.

### 6.4. Tự đối chiếu

| Thời điểm năm 2026 | WBS-10 | WBS-20 | Kết luận kiểm soát |
|---|---|---|---|
| 30/06 | AC-06 đã nghiệm thu; M10 có căn cứ thực tế | 8 giờ đã làm, chỉ 5 giờ duyệt; bị hoãn toàn bộ | M20 chưa đạt; không tính phí 5 giờ riêng lẻ |
| 04/07 | Nghiệm thu vẫn có hiệu lực | Đã duyệt đủ 8 giờ qua TS-20R | Đủ giờ được duyệt nhưng chưa có AC-07, chưa chứng minh đã nghiệm thu |
| 05/07 | M10 đã đạt trước đó | AC-07 nghiệm thu 8 giờ | M20 có căn cứ; INV-20 tiền công 8.000.000 đồng trước giảm giá |

Ngày 04/07 là ngày duyệt lại 3 giờ cũ, không phải ngày làm thêm 3 giờ. Trong mô hình, bước 0040 còn vướng hồ sơ trước ngày này; không kéo activity thực hiện 0030 sang tháng 7 để biến chi phí cũ thành chi phí mới.

Lịch logic cũng chưa xử lý quá tải nguồn lực. NV-07 được giao **11 giờ trong quỹ 8 giờ**, vượt 3 giờ. Có thể chuyển 3 giờ PS-08 sang người đủ năng lực khác hoặc sang thời điểm còn trống, rồi kiểm tra lại mốc của cả hai dự án. Không xóa nhu cầu PS-08 khỏi báo cáo để tuyên bố đã hết quá tải.

Hai hướng khắc phục phù hợp: chuẩn bị biểu mẫu và kiểm tra đủ biên bản trước khi gửi duyệt; bố trí người hỗ trợ rà hồ sơ và lịch duyệt sớm. Nếu muốn ghi chi phí hỗ trợ mới, phải có dữ kiện hoặc phê duyệt riêng; bài gốc không cung cấp khoản đó.

## 7. Mô phỏng định lượng: cùng một độ trễ, kết quả khác nhau

Đây là **bản sao tính lịch độc lập** để học cách đọc đường găng. Các thời lượng sau là giả định bổ sung, không phải giờ công thực tế của DV-07 và không được cộng vào chi phí dự án.

Quy ước:

- Một lịch làm việc đồng nhất, không ngày nghỉ; thời gian liên tục theo đơn vị ngày làm việc.
- Điểm t = 0 là đầu mô phỏng, t = 1 là hết một ngày làm việc.
- Mọi quan hệ FS, khoảng cách 0; các activity chưa bắt đầu.
- Mục tiêu bàn giao là t = 4. Không có giới hạn nguồn lực trong phép tính này.
- A và B độc lập; C phải chờ cả A lẫn B. D chờ C.

| Activity | Nội dung giả định | Thời lượng | Tiền nhiệm | Bắt đầu sớm | Kết thúc sớm | Bắt đầu muộn để giữ t = 4 | Total float |
|---|---|---:|---|---:|---:|---:|---:|
| A | Hoàn tất nghiệm thu tư vấn | 1 | Không | 0 | 1 | 1 | 1 |
| B | Hoàn tất hồ sơ triển khai | 2 | Không | 0 | 2 | 0 | 0 |
| C | Thủ tục nghiệm thu triển khai | 1 | A và B | 2 | 3 | 2 | 0 |
| D | Chuẩn bị bàn giao bộ chứng từ | 1 | C | 3 | 4 | 3 | 0 |

Trong ví dụ đơn giản này:

```text
Bắt đầu sớm(C) = max(Kết thúc sớm(A), Kết thúc sớm(B))
Kết thúc sớm = Bắt đầu sớm + Thời lượng
Total float = Bắt đầu muộn - Bắt đầu sớm
```

Các công thức là phép tính tay cho giả định trên. Khi nhập lịch, quan hệ khác hoặc thời điểm thực tế trong SAP, phải đọc kết quả và nhật ký của hệ thống, không áp công thức ngày số học một cách máy móc.

### Đề kiểm thử

Từ cùng trạng thái T0:

1. A bắt đầu muộn hơn 1 ngày, thời lượng không đổi.
2. A bắt đầu muộn hơn 2 ngày, thời lượng không đổi.
3. B bắt đầu muộn hơn 2 ngày, thời lượng không đổi.
4. Với trường hợp 3, người quản lý yêu cầu vẫn kết thúc tại t = 4. Có được chỉ gõ lại ngày D bằng 4 không?

### Kết quả tự đối chiếu

| Lượt độc lập | Kết thúc A | Kết thúc B | Bắt đầu C | Kết thúc D | Lệch mục tiêu t = 4 |
|---|---:|---:|---:|---:|---:|
| T0 | 1 | 2 | 2 | 4 | 0 |
| T1: A lùi 1 | 2 | 2 | 2 | 4 | 0 |
| T2: A lùi 2 | 3 | 2 | 3 | 5 | +1 |
| T3: B lùi 2 | 1 | 4 | 4 | 6 | +2 |

- T0 có đường găng B → C → D.
- T1 dùng hết dự trữ của A; A cũng trở thành nhánh chi phối tại điểm hội tụ.
- T2 làm nhánh A → C → D quyết định kết thúc mới.
- T3 đẩy bàn giao tới t = 6. Không thể khôi phục tính khả thi chỉ bằng cách nhập ngày kết thúc t = 4.

Nếu giữ mốc yêu cầu t = 4, phải báo phần thiếu thời gian và thử biện pháp thật: giải quyết nguyên nhân B bắt đầu muộn, giảm thời lượng có căn cứ hoặc thay nguồn lực phù hợp. Trong phép tính lùi đơn giản, nhánh B thiếu 2 ngày so với mục tiêu. Trên SAP, kiểm tra float và cảnh báo theo cấu hình thay vì cam kết rằng một trường luôn hiện chính xác cùng giá trị.

Đổi FS thành SS chỉ để lịch ngắn hơn là thay đổi quy tắc thực hiện. Chỉ chấp nhận nếu chủ nghiệp vụ xác nhận phần việc thực sự có thể chồng lấn và các điều kiện kiểm soát còn nguyên.

## 8. Từ mốc bàn giao đến FI, CO và SD: kiểm tra ảnh hưởng, không tự động ghi sổ

Phần này dùng **dữ liệu gốc DV-07**, không dùng các ngày tương đối của mô phỏng ở mục 7.

Theo quy ước bài tập, AC-06 tạo căn cứ doanh thu tháng 6 là:

```text
12 giờ × 1.000.000 + chi hộ được nghiệm thu 600.000
= 12.600.000 đồng
```

INV-10 ngày 02/07 chuyển khoản đã nghiệm thu chưa lập hóa đơn sang phải thu. Không ghi thêm lần nữa 12.600.000 đồng doanh thu chỉ vì tháng 7 có hóa đơn.

Với WBS-20, tháng 6 đã phát sinh 8 giờ thực làm và khoản tự chịu 400.000 đồng:

```text
Chi phí WBS-20 tháng 6 = 8 × 400.000 + 400.000
                       = 3.600.000 đồng
```

Do chưa có nghiệm thu WBS-20 trong tháng 6 nên doanh thu phần này tháng 6 bằng 0. Ngày 04/07 duyệt bổ sung không tạo thêm chi phí. Ngày 05/07, nghiệm thu 8 giờ tạo giá trị tiền công 8.000.000 đồng trước giảm giá. Sau chứng từ giảm giá được hai bên duyệt 500.000 đồng ngày 12/07, doanh thu WBS-20 tháng 7 còn 7.500.000 đồng. Tranh chấp hoặc thu thiếu tiền không tự đảo ngày nghiệm thu.

Như vậy, cảnh báo trễ hồ sơ cần được trao đổi với người phụ trách nghiệm thu, lập hóa đơn và chốt kỳ. Nhưng thay ngày dự báo trên PS không tự chứng minh đã có AC-07, cũng không tự cho phép ghi nhận doanh thu theo một ngày tùy chọn.

Nếu có cấu hình milestone billing, phải kiểm tra liên kết milestone với ngày trong billing plan và cơ chế khóa tương ứng. SAP mô tả trường hợp ngày lập hóa đơn theo mốc bị khóa đến khi PS xác nhận mốc hoàn thành tại [Milestone Billing](https://help.sap.com/docs/SAP_ERP/78e0627c34ef43879d72718e21ea517b/10aab6531de6b64ce10000000a174cb4.html?locale=en-US&state=PRODUCTION&version=6.18.latest). Không suy ra rằng mọi mốc trong mọi dự án đã có liên kết này. Cũng không dùng biến thể trả theo mốc hoặc trọn gói để thay đơn giá theo giờ của nhánh đang xét.

## 9. Lỗi thường gặp và cách lần theo nguyên nhân

| Hiện tượng | Nguyên nhân cần kiểm tra | Bằng chứng nên lấy |
|---|---|---|
| Đổi thời lượng nhưng mốc không đổi | Chưa tính lại, sai bộ ngày, còn dự trữ hoặc ngày bị cố định | Tham số, nhật ký, kết quả trước và sau |
| WBS-20 thực hiện 26/06 bị báo trái logic | FS đặt nhầm vào thực hiện thay vì cổng nghiệm thu | Sơ đồ quan hệ và điều khoản “chỉ được nghiệm thu sau” |
| M20 bị coi là đạt ngày 04/07 | Nhầm duyệt giờ với khách nghiệm thu | TS-20R đối chiếu AC-07 |
| Mốc bàn giao đẹp nhưng NV-07 vẫn trùng | Chỉ kiểm tra logic, chưa xử lý năng lực | Quỹ 8 giờ và phân công tổng 11 giờ của hai dự án |
| Cả hai nhánh trễ nhưng báo cáo chỉ nói một | Bỏ sót tiền nhiệm hoặc phạm vi network | Danh sách quan hệ tại activity hội tụ |
| Baseline luôn giống dự báo | Đã ghi đè mốc gốc | Phiên bản, ngày chụp và người phê duyệt |
| Đủ ngày thực tế nhưng không tìm thấy biên bản | Hoàn thành lịch không có bằng chứng nghiệp vụ | Mã hồ sơ, người ký và thời điểm nghiệm thu |
| Chi phí tháng 7 tăng vì duyệt lại 3 giờ | Ghi trùng giờ TS-20R hoặc đổi ngày chi phí sai | Dòng bảng giờ gốc và chứng từ chi phí tháng 6 |

Để theo dõi xu hướng, có thể dùng Milestone Trend Analysis nếu được triển khai: lưu các phiên bản tại những thời điểm báo cáo, đánh dấu milestone liên quan và so dự báo giữa các kỳ. SAP mô tả điều kiện phiên bản và cờ MTA tại [Milestone Trend Analysis](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/4dd8cb7b1c484b4b93af84d00f60fdb8/63f9bb53707db44ce10000000a174cb4.html). Một ảnh chụp hiện tại chỉ cho biết trạng thái hiện tại, chưa đủ cho kết luận xu hướng qua nhiều lần báo cáo.

## 10. Tiêu chí hoàn thành bài

Một kết quả đạt yêu cầu cần có:

- Sơ đồ activity giải thích được từng quan hệ bằng câu nghiệp vụ.
- Hai tiền nhiệm tại cổng nghiệm thu WBS-20: nghiệm thu WBS-10 và hồ sơ WBS-20 đủ điều kiện.
- Mốc kế hoạch, dự báo và thực tế được tách rõ, có mốc gốc để tính độ lệch.
- Bảng T0–T3 đúng, có giải thích vì sao A trễ một ngày chưa làm bàn giao trễ.
- Lịch NV-07 không còn vượt 8 giờ ngày 26/06; tác động lên PS-08 được kiểm tra.
- Không tính thêm 3 giờ khi duyệt TS-20R, không thêm 2 giờ chưa được duyệt.
- Đối chiếu được 12.600.000 đồng nghiệm thu tháng 6 với INV-10 tháng 7 mà không nhân đôi doanh thu.
- Nhật ký nêu rõ phần chạy trong SAP, phần mô phỏng và các chức năng chưa được cấu hình.

**Điểm cần nhớ:** quan hệ đúng làm rõ điều kiện và đường truyền chậm trễ. Quyết định bàn giao vẫn cần nguồn lực khả thi, hồ sơ đủ và bằng chứng nghiệm thu. Tính lại lịch là bước kiểm chứng, không phải sự phê duyệt thay cho khách hàng.

