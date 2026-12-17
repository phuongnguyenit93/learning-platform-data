# Quan sát giao dịch thực thay vì chỉ dựa vào mô tả lý tưởng khi khảo sát hiện trạng ERP

## 1. Vì sao phải quan sát công việc đang diễn ra?

Trong dự án **ERP_IMPLEMENTATION**, khảo sát hiện trạng (*as-is assessment*) là nền tảng để lựa chọn và thiết kế giải pháp ERP, phân tích fit–gap, quyết định cấu hình hoặc tùy biến, chuẩn bị tích hợp, phân quyền, di chuyển dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống. Nếu hiện trạng được ghi nhận sai, các công đoạn sau dễ tối ưu cho một quy trình “trên giấy” không phản ánh hoạt động thực tế.

Một quy trình mô tả trong tài liệu có thể là:

> “Mọi yêu cầu mua hàng được phê duyệt trước khi đặt hàng; kho nhận hàng theo đơn mua; kế toán chỉ ghi nhận hóa đơn sau khi đối chiếu đầy đủ.”

Nhưng tại hiện trường, nhân viên có thể đặt hàng gấp bằng điện thoại, trưởng bộ phận phê duyệt qua tin nhắn, kho nhập hàng từng phần, hóa đơn đến trước hàng hoặc dữ liệu được điều chỉnh bằng bảng tính ngoài hệ thống. Những khác biệt này ảnh hưởng trực tiếp đến quy tắc nghiệp vụ, dòng dữ liệu, người chịu trách nhiệm và khả năng kiểm soát khi đưa ERP vào vận hành.

**Mục tiêu của quan sát giao dịch thực** là tìm hiểu *một giao dịch đi từ lúc phát sinh nhu cầu đến lúc hoàn tất, được kiểm soát và đối soát như thế nào*, kể cả vòng lặp, chờ đợi, bàn giao, xử lý ngoại lệ và bước thực hiện ngoài hệ thống.

Sau bài học, người học có thể:

- Phân biệt quy trình được quy định, quy trình được kể lại, quy trình quan sát thấy và quy trình đích.
- Chọn mẫu giao dịch phù hợp, trực tiếp quan sát tác nghiệp và truy vết chứng cứ qua nhiều bộ phận/hệ thống.
- Mô tả các biến thể, điểm chờ, bước nhập liệu lặp, công việc thủ công và lỗ hổng kiểm soát bằng bằng chứng.
- Tổng hợp phát hiện thành bản đồ *as-is*, danh mục vấn đề, giả định và đầu vào cho fit–gap, dữ liệu, tích hợp, UAT.
- Xác nhận kết luận với người sở hữu quy trình mà không đồng nhất một tình huống hiếm gặp với toàn bộ hoạt động.

## 2. Bốn “phiên bản” của một quy trình cần phân biệt

| Phiên bản | Nguồn | Câu hỏi cần trả lời | Giới hạn |
| --- | --- | --- | --- |
| **Quy trình quy định** (*documented*) | SOP, quy chế phê duyệt, tài liệu ISO, hướng dẫn sử dụng | Công ty yêu cầu công việc được thực hiện thế nào? | Tài liệu có thể cũ hoặc chưa bao phủ ngoại lệ. |
| **Quy trình được kể lại** (*reported*) | Phỏng vấn quản lý, workshop SME và người dùng | Người tham gia tin rằng công việc thường diễn ra ra sao? | Dễ thiên về đường đi chuẩn hoặc bỏ qua thao tác ít được ghi nhớ. |
| **Quy trình thực thi** (*observed/actual*) | Quan sát tác nghiệp, dấu vết chứng từ, event log, báo cáo và kết quả đối soát | Giao dịch cụ thể đã diễn ra như thế nào, qua ai, khi nào, trên hệ thống nào? | Mẫu quan sát có thể nhỏ, dữ liệu log thiếu hoặc hành vi bị ảnh hưởng bởi người quan sát. |
| **Quy trình mục tiêu** (*to-be*) | Thiết kế ERP, nguyên tắc vận hành và kiểm soát đã được phê duyệt | Tổ chức sẽ vận hành thế nào sau khi thay đổi? | Phải được quyết định sau khi đã hiểu hiện trạng và ràng buộc thực tế. |

Các phiên bản không nhất thiết trùng nhau. Chênh lệch giữa *documented* và *actual* là **phát hiện cần giải thích**, chưa tự động là lỗi của nhân viên hoặc căn cứ yêu cầu ERP mô phỏng đúng thói quen cũ.

Ví dụ, thực tế có bước duyệt khẩn qua điện thoại vì hệ thống hiện tại không cho duyệt từ xa. Nhóm dự án cần xác định quy định có cho phép phê duyệt khẩn không, bằng chứng phê duyệt được lưu thế nào, rủi ro ở đâu và ERP có thể hỗ trợ luồng duyệt hợp lệ nào. **Không chép nguyên hành vi phát sinh vào thiết kế mục tiêu trước khi đánh giá kiểm soát và giá trị nghiệp vụ.**

## 3. Bằng chứng cần thu thập: kết hợp ba góc nhìn

Mỗi phát hiện có độ tin cậy cao hơn khi được kiểm chứng từ các nguồn có bản chất khác nhau.

| Góc nhìn | Phương pháp | Thông tin thường tìm thấy | Giới hạn cần quản lý |
| --- | --- | --- | --- |
| **Người thực hiện** | Phỏng vấn, quan sát tại bàn làm việc (*job shadowing*), người dùng tự diễn giải thao tác | Vì sao phải làm bước thủ công, trường hợp ngoại lệ, kiến thức ngầm | Có thể quên chi tiết, bỏ qua thao tác “quá quen” hoặc mô tả cách làm lý tưởng. |
| **Chứng từ và dữ liệu** | Truy vết một case từ yêu cầu đến thanh toán/hạch toán; đối chiếu tài liệu và số liệu | Số chứng từ, số lượng, giá trị, người duyệt, sai lệch, dấu thời gian | Chứng từ thiếu mã liên kết, có bản ngoài hệ thống, chênh lệch giữa bản sửa và bản gốc. |
| **Dấu vết hệ thống** | Nhật ký giao dịch, audit log, workflow history, sự kiện tích hợp, báo cáo ngoại lệ | Trình tự sự kiện, điểm chờ, bước hoàn tác, chuyển trạng thái, thao tác làm lại | Một số công việc offline không hiện trên log; đồng hồ và mã giao dịch có thể không đồng nhất. |

**Tam giác hóa chứng cứ** (*triangulation*) là đối chiếu kết quả từ ít nhất hai nguồn thích hợp. Ví dụ, quản lý nói “không có phê duyệt ngoài hệ thống”, nhưng log chỉ có thao tác tạo đơn và kho vẫn nhận hàng. Đừng kết luận ngay “không phê duyệt”; có thể phê duyệt ở email hoặc qua một hệ thống khác. Phải hỏi người làm, kiểm tra quy tắc và chứng từ được phép sử dụng, rồi ghi rõ kết luận và mức độ chắc chắn.

Tài liệu quan sát nên tách **sự kiện đã kiểm chứng**, **lời giải thích của người tham gia**, **suy luận của nhóm khảo sát** và **điểm chưa xác minh**. Cách tách này giúp hạn chế sai lệch khi chuyển phát hiện sang thiết kế ERP.

## 4. Chuẩn bị khảo sát: chọn phạm vi theo mục tiêu kinh doanh

Không thể quan sát mọi giao dịch. Cần ưu tiên quy trình có tần suất, giá trị, rủi ro hoặc phụ thuộc hệ thống lớn. Trong phạm vi ERP, các nhóm thường gồm:

- **Procure-to-Pay (P2P):** từ yêu cầu mua hàng tới nhận hàng, hóa đơn, ghi nhận công nợ và thanh toán.
- **Order-to-Cash (O2C):** từ đơn bán, kiểm tra tín dụng/tồn kho đến giao hàng, hóa đơn, thu tiền và đối soát.
- **Record-to-Report (R2R):** bút toán, đóng kỳ, đối soát sổ phụ – sổ cái và lập báo cáo.
- **Inventory/Warehouse:** nhập – xuất – chuyển kho, kiểm kê, trả hàng, lô/serial và giá vốn nếu áp dụng.
- **Các luồng liên quan khác:** sản xuất, bảo trì, quản lý tài sản, nhân sự hoặc mua sắm dịch vụ tùy phạm vi dự án.

Mỗi luồng khảo sát nên có **điểm bắt đầu, điểm kết thúc, các phòng ban và hệ thống liên quan, chứng từ chính và tiêu chí hoàn thành**.

Ví dụ, nếu chỉ khảo sát “nhập kho”, nhóm sẽ thấy kho ghi nhận số lượng nhưng bỏ sót ảnh hưởng lên hóa đơn, công nợ và giá vốn. Xác định luồng P2P từ yêu cầu mua đến đối soát công nợ cho phép kiểm tra điểm bàn giao giữa mua hàng, kho và tài chính.

### 4.1. Danh sách câu hỏi trước khi đến hiện trường

1. Quy trình phục vụ mục tiêu gì, ai là chủ quy trình và ai sử dụng đầu ra?
2. Giao dịch bắt đầu bằng tín hiệu/chứng từ nào, kết thúc khi nào được coi là hoàn tất?
3. Những hệ thống, bảng tính, email và bên thứ ba nào tham gia?
4. Số lượng giao dịch, phân bố theo ngày/tuần, cao điểm và kỳ chốt là bao nhiêu?
5. Các biến thể nào có rủi ro cao: hàng về thiếu, trả hàng, hạn mức tín dụng, thay đổi giá, hạch toán đảo?
6. Cần sự hiện diện của những vai trò nào để theo dấu trọn vẹn?
7. Chứng từ nào được phép xem, có cần ẩn dữ liệu cá nhân, giá nhạy cảm hay thông tin khách hàng không?
8. Điều gì sẽ là bằng chứng đủ để xác nhận một phát hiện?

**Đầu ra bước chuẩn bị:** kế hoạch quan sát ngắn gọn có mục tiêu, danh sách case dự kiến, người điều phối, lịch, quyền truy cập, nguồn bằng chứng và phạm vi giới hạn.

## 5. Chọn mẫu giao dịch: phải có “bình thường” và “ngoại lệ”

Chỉ quan sát một ca chuẩn rất dễ tạo ấn tượng sai rằng quy trình đã nhất quán. Chọn mẫu có chủ đích nhằm khám phá **biến thể và rủi ro**, đồng thời ghi rõ phương pháp để không suy rộng sai.

### 5.1. Các chiều chọn mẫu hữu ích

| Chiều chọn mẫu | Ví dụ cần bao phủ |
| --- | --- |
| **Loại giao dịch** | Chuẩn, khẩn, hủy/sửa, hoàn trả, giao một phần, sai giá, trễ phê duyệt |
| **Thời điểm** | Ngày bình thường, cuối tháng, kỳ khóa sổ, kiểm kê, cao điểm mùa vụ |
| **Đơn vị/địa điểm** | Chi nhánh, kho, pháp nhân, kênh bán hàng và ca làm việc |
| **Giá trị/độ phức tạp** | Giao dịch thấp/cao giá trị, nhiều dòng, nhiều cấp duyệt, nhiều tiền tệ nếu có |
| **Nguồn và điểm đến** | ERP cũ, bảng tính, WMS, POS, ngân hàng, ứng dụng phê duyệt |
| **Kết quả** | Thành công lần đầu, phải sửa, hoàn tác, bỏ dở hoặc xử lý bằng tay |

Nếu mục tiêu là **khám phá rủi ro**, có thể chủ đích chọn nhiều ngoại lệ để học nhanh. Nếu mục tiêu là **ước lượng tỷ lệ lỗi đại diện cho toàn bộ giao dịch**, cần khung mẫu, phương pháp chọn và quy mô mẫu phù hợp, tránh coi mẫu thuận tiện là thống kê đại diện.

### 5.2. Thiết kế mã case và tiêu chí chọn

Mỗi giao dịch cần một **case ID** để ghép sự kiện xuyên các hệ thống, ví dụ mã yêu cầu mua, PO, phiếu nhập và hóa đơn được liên kết trong cùng hồ sơ truy vết. Khi một PO có nhiều lần nhận hàng hoặc nhiều hóa đơn, cần giữ quan hệ **một–nhiều**, không ép thành một dòng khiến biến thể biến mất.

Có thể dùng bảng chọn mẫu sau:

| Case ID ẩn danh | Loại giao dịch | Đơn vị | Lý do chọn | Phạm vi truy vết |
| --- | --- | --- | --- | --- |
| P2P-01 | Mua hàng chuẩn | Kho A | Đối chiếu quy trình bình thường | Yêu cầu → PO → nhận → hóa đơn → công nợ |
| P2P-02 | Nhận từng phần | Kho B | Kiểm tra khối lượng và số dư còn mở | PO → hai lần nhận → hóa đơn → đối soát |
| P2P-03 | Sai giá hóa đơn | Kho A | Kiểm tra phê duyệt sai lệch | PO → hóa đơn → xử lý sai giá → hạch toán |
| P2P-04 | Mua gấp | Kho B | Kiểm tra ngoại lệ và quyền duyệt | Đề nghị khẩn → xác nhận → nhận hàng → hợp thức hóa theo quy định |

Mã ẩn danh giúp làm việc với bằng chứng mà hạn chế lan truyền thông tin thương mại nhạy cảm. Giữ bảng liên kết mã thật trong môi trường có quyền truy cập phù hợp theo chính sách doanh nghiệp.

## 6. Kỹ thuật quan sát một giao dịch tại hiện trường

Quan sát nên kết hợp **người thực hiện thao tác thật** và **người khảo sát đặt câu hỏi làm rõ**, tránh biến buổi khảo sát thành trình diễn một luồng hoàn hảo do nhà cung cấp hoặc quản lý chuẩn bị.

### 6.1. Các bước cho một phiên quan sát

1. **Xác nhận case và người thực hiện:** chọn một giao dịch phù hợp, làm rõ phần nào có thể xem trực tiếp và phần nào phải truy lại bằng hồ sơ.
2. **Ghi điều kiện ban đầu:** nhu cầu phát sinh, nguồn dữ liệu, người khởi tạo, hệ thống và trạng thái trước thao tác.
3. **Quan sát từng thao tác:** người dùng tìm dữ liệu ở đâu, nhập những trường nào, copy/paste gì, nhận thông báo nào, có phải chờ hay nhờ người khác không.
4. **Theo dấu bàn giao:** xác nhận lúc nào giao dịch chuyển sang kho, kế toán hoặc hệ thống bên ngoài; bằng chứng là sự kiện, chứng từ hay thông báo.
5. **Ghi trường hợp khác đường chuẩn:** hành động sửa, làm lại, đổi người phê duyệt, sử dụng bảng tính, gửi email, ghi chú tay.
6. **Đặt câu hỏi nguyên nhân:** vì sao cần cách làm đó, có chính sách nào quy định, làm cách khác sẽ dẫn tới hệ quả gì?
7. **Xác minh điểm kết thúc:** người nhận kết quả đã kiểm tra, hạch toán và đối soát ra sao; case được coi là đóng khi nào.
8. **Ghi bằng chứng và điểm chưa rõ:** mã ẩn danh, thời điểm, vai trò, phiên bản hệ thống, loại chứng cứ, nguồn xác nhận và câu hỏi tiếp theo.

Ưu tiên quan sát **hành động thật và thứ tự thật**. Nếu người dùng nói “bước này thường tự động”, cần xem dấu vết ở một giao dịch cụ thể; nếu họ nói “chúng tôi thường làm thủ công”, cần xác minh mức độ thường xuyên và lý do.

### 6.2. Mẫu ghi nhận một bước

| Trường | Ví dụ ghi chép |
| --- | --- |
| Case | P2P-02 |
| Bước | Nhận hàng lần 1 |
| Kích hoạt | Xe giao 70/100 sản phẩm trong đơn mua |
| Vai trò | Nhân viên kho; quản lý kho xác nhận ngoại lệ |
| Ứng dụng | WMS để quét nhận; ERP cũ nhận dữ liệu đồng bộ |
| Dữ liệu vào/ra | PO 100; phiếu nhận 70; số lượng PO còn mở 30 |
| Thực tế quan sát | Kho quét 70; chờ đồng bộ; nhân viên kiểm tra lại trên ERP |
| Thao tác ngoài hệ thống | Ghi chú ETA 30 sản phẩm còn lại vào bảng theo dõi |
| Chứng cứ | Phiếu nhận ẩn danh, event WMS, trạng thái PO, bản theo dõi ngoại lệ |
| Câu hỏi mở | Ai cập nhật ETA? Nếu nhận thừa hoặc hàng hỏng thì quy trình thế nào? |

Ghi riêng **thời gian thao tác** (người dùng thực sự làm) với **thời gian chờ** (phê duyệt, đồng bộ, phản hồi bên thứ ba). Hai loại thời gian có cách xử lý khác nhau: tự động hóa thao tác không giải quyết được chờ do thiếu thẩm quyền hoặc thiếu thông tin.

## 7. Truy vết giao dịch xuyên phòng ban và hệ thống

Điểm khác biệt lớn giữa quan sát một màn hình và khảo sát ERP là **truy vết đầu-cuối**. Một nghiệp vụ có thể đi qua nhiều ứng dụng với mã chứng từ khác nhau. Cần làm rõ khóa liên kết giữa chúng và thời điểm thông tin trở thành số liệu có giá trị sử dụng.

### 7.1. Chuỗi chứng cứ P2P điển hình

```mermaid
flowchart TD
    A[Nhu cầu mua hàng] --> B[Yêu cầu mua và phê duyệt]
    B --> C[Đơn mua hàng PO]
    C --> D[Nhận hàng tại kho]
    D --> E[Cập nhật tồn kho]
    C --> F[Hóa đơn nhà cung cấp]
    E --> G[Đối chiếu PO - nhận hàng - hóa đơn]
    F --> G
    G --> H{Đủ điều kiện ghi nhận?}
    H -->|Có| I[Ghi nhận công nợ / bút toán]
    H -->|Chưa| J[Xử lý sai lệch, bổ sung chứng từ]
    J --> G
    I --> K[Đối soát và hoàn tất]
```

Sơ đồ chỉ minh họa logic; trong thực tế, hóa đơn có thể đến trước hàng hoặc một đơn có nhiều lần nhận. Mục đích khảo sát là xác định **những nhánh thực tế đang xuất hiện**, không ép dữ liệu chứng minh đường đi trong sơ đồ.

### 7.2. Dấu vết sự kiện tối thiểu

Để tái dựng chuỗi, có thể thiết kế bảng sự kiện với các trường:

| Trường | Vai trò |
| --- | --- |
| `case_id` / mã liên kết | Gắn các sự kiện cùng giao dịch hoặc cùng chuỗi giao dịch |
| `event_time` | Thời điểm thực hiện, có múi giờ/quy ước rõ |
| `activity` | Hoạt động hoặc thay đổi trạng thái |
| `actor_role` | Vai trò thực hiện/phê duyệt, theo quyền xem phù hợp |
| `source_system` | ERP cũ, WMS, ứng dụng phê duyệt, hệ thống kế toán |
| `business_document` | Loại chứng từ và mã liên kết (ưu tiên ẩn danh) |
| `status_before/after` | Phát hiện vòng lặp, hoàn tác, sửa hoặc giao dịch còn mở |
| `exception_flag` / ghi chú | Diễn giải chênh lệch và nguồn bằng chứng xác nhận |

Một bản truy vết minh họa:

| Case | Thời điểm | Hệ thống/vai trò | Sự kiện |
| --- | --- | --- | --- |
| P2P-02 | 02/09, 09:15 | Mua hàng / ERP cũ | Tạo PO số lượng 100 |
| P2P-02 | 02/09, 14:20 | Quản lý / workflow | Duyệt PO |
| P2P-02 | 04/09, 08:30 | Kho / WMS | Nhận 70 sản phẩm |
| P2P-02 | 04/09, 08:47 | Tích hợp / ERP cũ | Nhận sự kiện WMS, cập nhật tồn 70 |
| P2P-02 | 05/09, 10:00 | Kế toán / ERP cũ | Nhận hóa đơn 100, chờ đối chiếu |
| P2P-02 | 08/09, 16:10 | Kho / WMS | Nhận 30 còn lại |
| P2P-02 | 08/09, 16:25 | Kế toán / ERP cũ | Xác nhận đủ điều kiện và đối soát |

*Thời điểm, mã và số lượng là ví dụ giả định.* Bằng chứng cần kiểm tra bao gồm số lượng còn mở sau lần nhận đầu, lý do hóa đơn chờ và điều kiện đóng giao dịch. Kết luận không nên chỉ dựa trên trạng thái “đã hoàn thành” cuối cùng mà bỏ qua thời gian chờ hoặc thao tác trung gian.

### 7.3. Khi không có log đầy đủ

Một số tổ chức chưa bật audit log, lưu dữ liệu phân tán hoặc thao tác ngoài hệ thống. Khi đó:

- Truy vết bằng **số chứng từ, dấu thời gian, lịch sử sửa, bản xuất báo cáo** và đối chiếu với người phụ trách.
- Dùng giao dịch đã hoàn tất để **walkthrough hồi cứu** kết hợp quan sát một giao dịch đang diễn ra.
- Ghi “không xác minh được thời điểm” thay vì đoán thời gian thực hiện.
- Chỉ rõ phần nào do con người diễn giải, phần nào có chứng cứ hệ thống.
- Đề xuất cơ chế ghi vết trong giải pháp ERP mới nếu kiểm soát hoặc nhu cầu phân tích đòi hỏi.

Không được cho rằng “không xuất hiện trong log” nghĩa là “không xảy ra”. Tương tự, ảnh chụp màn hình một trạng thái cuối không chứng minh đầy đủ các bước phê duyệt và kiểm soát trước đó.

## 8. Ví dụ tổng hợp: kết quả khảo sát khác với mô tả ban đầu

*Tình huống sau hoàn toàn giả định để luyện phương pháp khảo sát.*

Một doanh nghiệp phân phối cho biết: “mọi đơn mua đều được duyệt trên hệ thống trước khi đặt; kho nhận đủ một lần; hóa đơn được đối chiếu tự động”. Nhóm ERP quan sát và truy vết **24 đơn mua** trong bốn tuần, chọn có chủ đích cả đơn thường và đơn có ngoại lệ.

Phân loại **theo ngoại lệ chính** của từng đơn để không đếm trùng:

| Phân loại chính | Số đơn | Tỷ lệ trong mẫu | Phát hiện cần làm rõ |
| --- | ---: | ---: | --- |
| Luồng chuẩn, không phát hiện ngoại lệ trọng yếu | 11 | 45,8% | Xác minh có thực sự đủ các bước và bằng chứng phê duyệt |
| Nhận hàng nhiều lần | 5 | 20,8% | Đối soát số lượng còn mở và hóa đơn đến lệch thời điểm |
| Sai khác giá/điều kiện hóa đơn | 4 | 16,7% | Quy tắc dung sai, thẩm quyền chấp nhận sai lệch |
| Mua hàng khẩn | 4 | 16,7% | Cơ chế duyệt và ghi nhận ngoại lệ |
| **Tổng** | **24** | **100,0%** | — |

Ngoài phân loại chính, nhóm phát hiện **7/24 đơn (29,2%)** có ít nhất một bước xử lý bằng bảng tính hoặc trao đổi ngoài hệ thống. Đây là **đặc điểm giao cắt**: bảy đơn đó đã nằm trong các nhóm ở bảng trên, **không cộng thành 31 đơn**. Cần ghi rõ bước ngoài hệ thống nào tạo rủi ro và việc đó có được quy định/được kiểm soát hay không.

**Cách diễn giải đúng:**

- Trong **mẫu đã chọn**, có đủ bằng chứng để bác bỏ giả định rằng mọi đơn mua đều theo một luồng chuẩn, nhận đủ một lần và không cần xử lý thủ công.
- Vì mẫu **được chọn có chủ đích nhằm tìm ngoại lệ**, không thể kết luận 29,2% là tỷ lệ xử lý thủ công của **toàn bộ** đơn mua trong doanh nghiệp.
- Cần bổ sung số liệu quần thể hoặc chọn mẫu đại diện nếu quyết định đầu tư dựa vào mức độ phổ biến của ngoại lệ.
- Cần điều tra *vì sao* bảy đơn dùng thao tác ngoài hệ thống: thiếu tính năng, thiếu tích hợp, thiếu quyền, yêu cầu nghiệp vụ đặc biệt hay thói quen có thể thay đổi.

### 8.1. Chuyển phát hiện thành yêu cầu thiết kế và kiểm thử

| Quan sát đã kiểm chứng | Giả thuyết cần kiểm tra | Đầu vào cho thiết kế/fit–gap | Bằng chứng UAT tương ứng |
| --- | --- | --- | --- |
| Một PO nhận nhiều lần | ERP cũ không hiển thị rõ số lượng còn mở | Hỗ trợ nhận từng phần, trạng thái PO còn mở, dữ liệu đối chiếu | Nhận 70/100 rồi 30/100, không ghi trùng, số dư đúng |
| Hóa đơn đến trước khi nhận đủ | Quy tắc đối chiếu thiếu nhánh chờ hóa đơn | Thiết kế trạng thái treo, dung sai, người có quyền xử lý | Hóa đơn 100 khi mới nhận 70 phải được xử lý theo chính sách đã duyệt |
| Duyệt mua khẩn qua trao đổi ngoài hệ thống | Workflow hiện tại khó dùng khi người duyệt vắng mặt | Phê duyệt khẩn có điều kiện, dấu vết và kiểm soát | Người không đủ thẩm quyền không thể tự vượt hạn mức |
| Bảng tính dùng để theo dõi ETA | Dữ liệu cập nhật từ nhà cung cấp chưa có chỗ ghi nhận | Tính năng theo dõi ngày hẹn/đồng bộ với nguồn tin | ETA thay đổi, người mua và kho nhìn cùng trạng thái |

Mỗi giả thuyết còn phải xác minh với chủ quy trình và chuyên gia kiểm soát. Không phải bất cứ bảng tính nào cũng cần thay bằng tùy biến ERP; một số có thể xử lý bằng báo cáo chuẩn, cấu hình workflow hoặc thống nhất trách nhiệm cập nhật dữ liệu.

## 9. Vẽ bản đồ as-is thể hiện bàn giao, chờ đợi và ngoại lệ

Bản đồ hiện trạng nên mô tả **người làm, hệ thống sử dụng, đầu vào/đầu ra, điểm quyết định và nhánh ngoại lệ**. Với quy trình liên phòng ban, *swimlane* hoặc bảng theo vai trò cho thấy giao dịch bị trì hoãn ở đâu. Việc vẽ chỉ một đường mũi tên không đủ nếu bỏ qua luồng quay lại và hoạt động ngoài hệ thống.

Ví dụ bảng bàn giao cho P2P:

| Bước | Vai trò | Đầu ra | Bên nhận | Rủi ro quan sát |
| --- | --- | --- | --- | --- |
| Tạo nhu cầu | Phòng sử dụng | Yêu cầu mua | Mua hàng | Thiếu dữ liệu ưu tiên, mục đích hoặc hạn mức |
| Duyệt | Quản lý có thẩm quyền | Trạng thái chấp thuận | Mua hàng | Chờ duyệt, duyệt ngoài hệ thống, không truy vết |
| Đặt hàng | Mua hàng | PO | Nhà cung cấp/kho | Đổi giá hoặc giao từng phần chưa cập nhật |
| Nhận hàng | Kho | Phiếu nhận, số lượng thực | Mua hàng/kế toán | Sai số lượng, hàng hỏng, đồng bộ trễ |
| Đối chiếu hóa đơn | Kế toán | Chứng từ đối chiếu, công nợ | Người xử lý ngoại lệ | Lệch PO – nhận hàng – hóa đơn |
| Đối soát và đóng | Kế toán/chủ quy trình | Xác nhận hoàn tất | Báo cáo quản trị | Case đóng nhưng có sai lệch chưa xử lý |

Mỗi nhánh bất thường cần được chú thích **tần suất quan sát, bằng chứng và vai trò quyết định**. Bản đồ *as-is* không nhất thiết phải đẹp hoặc quá chi tiết; nó phải đủ để nhóm thiết kế, tích hợp, dữ liệu và kiểm thử **hiểu đúng tình huống cần xử lý**.

### 9.1. Ghi cả công việc không tạo giá trị trực tiếp

Trong quan sát, cần nhận diện:

- **Nhập lại dữ liệu:** gõ cùng một mã hàng, nhà cung cấp hoặc giá vào nhiều ứng dụng.
- **Tìm kiếm/đối chiếu thủ công:** tải Excel từ hai hệ thống để so trạng thái.
- **Chuyển tay:** gửi chứng từ bằng email thay cho tích hợp có kiểm soát.
- **Chờ đợi:** phê duyệt, xử lý sai lệch, đồng bộ dữ liệu, phụ thuộc nhà cung cấp.
- **Làm lại:** sửa giá, hoàn tác, tái nhập dữ liệu, kiểm thử lại khi trạng thái sai.
- **Ngoại lệ không rõ trách nhiệm:** chuyển qua lại giữa kho và kế toán nhưng không ai sở hữu việc đóng.

Hãy ghi **nguyên nhân giả định** và **bằng chứng cần bổ sung**; không tự động kết luận mọi thao tác thủ công là lãng phí. Một bước kiểm tra thủ công có thể là kiểm soát bắt buộc, cần giữ hoặc thay bằng kiểm soát tương đương được chấp nhận.

## 10. Đo lường hiệu suất từ giao dịch thực: đúng công thức, đúng giới hạn

Khi dữ liệu có chất lượng đủ tốt, nhóm khảo sát có thể đo:

| Chỉ số | Cách tính | Ý nghĩa và lưu ý |
| --- | --- | --- |
| **Lead time giao dịch** | Thời điểm hoàn tất − thời điểm bắt đầu | Bao gồm cả thao tác và chờ; phải xác định mốc thống nhất |
| **Thời gian chờ phê duyệt** | Thời điểm duyệt − thời điểm gửi duyệt | Có thể bị ảnh hưởng lịch làm việc, mức ưu tiên, người duyệt |
| **First-pass completion rate** | Số case hoàn tất không cần làm lại / tổng case đủ điều kiện | Cần định nghĩa rõ “làm lại” và mẫu số |
| **Tỷ lệ xử lý ngoại lệ** | Số case có ngoại lệ theo định nghĩa / tổng case được kiểm tra | Không suy rộng mẫu có chủ đích thành tỷ lệ quần thể |
| **Tỷ lệ thao tác ngoài hệ thống** | Số case có bước offline/ngoài hệ thống / tổng case kiểm tra | Cần kiểm chứng tính chất, nguyên nhân và mức độ kiểm soát |
| **Tỷ lệ đối soát đạt** | Số hồ sơ đạt tiêu chí đối soát / số hồ sơ cần đối soát | Tiêu chí và dung sai do chủ nghiệp vụ phê duyệt |
| **Số lần bàn giao** | Số lần chuyển người/bộ phận trong một case | Nhiều lần bàn giao có thể là kiểm soát hợp lý hoặc dấu hiệu ách tắc |

Ví dụ, nếu một đơn được tạo lúc 09:00 ngày 2 và hoàn tất lúc 09:00 ngày 5, **lead time theo thời gian lịch là 72 giờ**, không đồng nghĩa nhân viên đã làm 72 giờ công. Muốn đo thời gian lao động phải quan sát hoặc có dữ liệu hoạt động đủ chi tiết. Đồng thời, nếu log được trích xuất từ nhiều hệ thống, cần chuẩn hóa **múi giờ, độ chính xác dấu thời gian và quy tắc gắn mã case** trước khi tính.

Có thể áp dụng *process mining* khi hệ thống ghi được các sự kiện có **case ID, hoạt động, thời điểm** đáng tin. Nó giúp phát hiện đường đi phổ biến, vòng lặp, điểm nghẽn và chênh lệch so với quy trình chuẩn. Nhưng công cụ không nhìn thấy phê duyệt qua điện thoại, thao tác trên bảng tính không có log hoặc nguyên nhân con người phía sau một khoảng chờ. Vì vậy **process mining bổ sung cho quan sát hiện trường**, không thay thế việc phỏng vấn và xác minh nghiệp vụ.

## 11. Phân loại phát hiện để không biến mọi chênh lệch thành yêu cầu tùy biến

Một giao dịch khác SOP có thể dẫn đến nhiều hướng xử lý. Nhóm khảo sát cần phân loại trước khi quyết định thay đổi ERP.

| Loại phát hiện | Dấu hiệu | Hướng xử lý ban đầu |
| --- | --- | --- |
| **Quy trình/quy định chưa rõ** | Các đơn vị hiểu điều kiện duyệt khác nhau | Chủ quy trình làm rõ chính sách, thống nhất cách quyết định |
| **Thiếu năng lực hệ thống** | Không có chức năng nhận từng phần, theo dõi trạng thái chờ | Xem cấu hình chuẩn, workflow, tích hợp hoặc giải pháp khác |
| **Dữ liệu yếu** | Mã hàng trùng, sai đơn vị tính, trạng thái dữ liệu không khớp | Giao chủ dữ liệu, lập quy tắc làm sạch, ánh xạ và đối soát |
| **Lỗi tích hợp/vận hành** | Trạng thái WMS và ERP cập nhật trễ, giao dịch bị lặp | Xem cơ chế đồng bộ, retry, giám sát, xử lý trùng và kiểm thử |
| **Bất cập phân quyền** | Người có nhiệm vụ không được thao tác; người khác vượt quyền | Thiết kế vai trò, phân tách nhiệm vụ, cơ chế ủy quyền hợp lệ |
| **Thiếu đào tạo/kỷ luật cập nhật** | Chức năng có sẵn nhưng người dùng không biết hoặc chưa theo quy trình | Đào tạo theo vai trò, cải thiện hướng dẫn, đo mức sử dụng |
| **Ngoại lệ nghiệp vụ chính đáng** | Trả hàng, nhập thiếu, hợp đồng đặc thù, cấp phép theo ngữ cảnh | Thiết kế nhánh ngoại lệ có quy tắc và người chịu trách nhiệm |
| **Bước kiểm soát bắt buộc** | Kiểm đếm độc lập, đối soát chứng từ, duyệt hạn mức | Bảo toàn mục tiêu kiểm soát khi thay đổi cách thực hiện |

**Nguyên tắc:** phát hiện hiện trạng là **đầu vào để phân tích fit–gap**, không phải yêu cầu giải pháp đã được phê duyệt. Mọi đề nghị thay đổi quan trọng cần giải thích mục tiêu kinh doanh, tác động dữ liệu, tích hợp, quyền, kiểm thử, chi phí, tiến độ và khả năng tiếp nhận của người dùng.

## 12. Vai trò và cơ chế xác nhận phát hiện

Để tránh bản khảo sát chỉ phản ánh ý kiến người lập tài liệu, cần phân công rõ người thu thập, người xác minh sự kiện, người quyết định quy trình và người sử dụng đầu ra.

| Hoạt động | Người chính | Người cần xác nhận/tham gia |
| --- | --- | --- |
| Chọn phạm vi và mẫu giao dịch | Business Analyst/PM khảo sát | Chủ quy trình, SME, chủ dữ liệu và bộ phận kiểm soát khi cần |
| Quan sát và lập hồ sơ chứng cứ | BA, tư vấn chức năng | Người trực tiếp làm việc, người quản lý nghiệp vụ |
| Truy vết tích hợp và audit log | Kiến trúc sư/tích hợp, IT | Chủ hệ thống, bảo mật, chủ dữ liệu |
| Phân tích sai lệch sổ liệu và số dư | Data lead, chuyên gia đối soát | Kế toán/kho và người có thẩm quyền chấp nhận dữ liệu |
| Xác nhận bản đồ as-is | BA tổng hợp | Chủ quy trình và đại diện các phòng ban liên quan |
| Đề xuất quy trình to-be/fit–gap | Tư vấn ERP cùng chủ nghiệp vụ | IT, bảo mật, dữ liệu, người phê duyệt thiết kế |
| Chốt mức ưu tiên và phạm vi triển khai | Chủ dự án/ban chỉ đạo theo ủy quyền | Chủ quy trình, PM, kiến trúc, vận hành, quản trị thay đổi |

Người trực tiếp quan sát có thể mô tả **đã xảy ra gì**; quyết định **cần thay đổi chính sách hay chấp nhận ngoại lệ** thuộc chủ quy trình hoặc cấp có thẩm quyền. Nên tổ chức phiên xác nhận (*playback workshop*) để các phòng ban cùng xem bản đồ và mẫu giao dịch, phân biệt sự kiện với giả định, rồi xác nhận các điểm còn tranh luận.

Nếu hai bộ phận đưa ra cách giải thích khác nhau, ghi rõ **hai góc nhìn và chứng cứ của từng bên** trong nhật ký vấn đề; không tự chọn một mô tả làm sự thật vì người phát biểu có chức danh cao hơn.

## 13. Kiểm soát sai lệch khi quan sát

Quan sát thực địa cũng có những giới hạn phương pháp luận:

- **Hiệu ứng quan sát (*Hawthorne effect*):** khi biết có người quan sát, nhân viên có thể làm đúng quy trình hơn bình thường. Hãy kết hợp quan sát trực tiếp với lịch sử giao dịch, log và phản hồi sau phiên.
- **Thiên lệch lựa chọn mẫu:** chỉ xem những case “dễ trình diễn” hoặc những case lỗi nổi bật có thể làm méo bức tranh. Ghi rõ mẫu và mục tiêu chọn.
- **Thiên lệch hồi tưởng:** khi kể lại giao dịch cũ, người thực hiện có thể nhớ sai trình tự. Dùng chứng từ và timestamp để xác minh.
- **Nhầm tương quan với nguyên nhân:** một case chậm đồng thời có nhiều bước duyệt không có nghĩa mọi độ trễ do phê duyệt; có thể chờ hàng, thiếu dữ liệu hoặc hệ thống bị gián đoạn.
- **Nhầm trạng thái cuối với quá trình:** giao dịch đã hạch toán đúng vẫn có thể đã bị sửa nhiều lần hoặc thiếu bằng chứng duyệt.
- **Vùng mù ngoài hệ thống:** thao tác điện thoại, chat, spreadsheet hoặc bên thứ ba không ghi log phải được xem xét bằng phương pháp phù hợp.
- **Phụ thuộc thời điểm:** quy trình cuối kỳ, cuối năm, mùa cao điểm khác với ngày thường.

Đối với các phát hiện quan trọng, luôn hỏi **“chứng cứ nào có thể bác bỏ kết luận hiện tại?”**. Ví dụ, nếu cho rằng việc cập nhật kho bị trễ do tích hợp, hãy kiểm tra log nguồn phát sự kiện, log nhận, thời gian xử lý và chứng từ của ít nhất vài case trước khi quy nguyên nhân cho middleware.

## 14. Quản lý dữ liệu và đạo đức trong quan sát thực tế

Khảo sát cần tạo bằng chứng nhưng không vì thế được mở rộng quyền truy cập ngoài phạm vi được cho phép. Một số hồ sơ liên quan đến nhân viên, thông tin ngân hàng, giá mua, lương, dữ liệu khách hàng hoặc các quyết định thương mại nhạy cảm. Cách tổ chức phù hợp gồm:

1. **Xác nhận phạm vi và quyền xem** theo chính sách doanh nghiệp; chỉ xem các trường cần thiết cho mục tiêu khảo sát.
2. **Ẩn danh/mã hóa định danh** trong bản đồ, bảng ví dụ và tài liệu đào tạo; quản lý bảng ghép mã riêng bằng cơ chế được cấp phép.
3. **Ưu tiên bản trích xuất tối thiểu** và dùng dữ liệu giả lập trong demo hoặc kiểm thử khi có thể.
4. **Không ghi mật khẩu, token hoặc thông tin xác thực** vào tài liệu quan sát; không yêu cầu người dùng chia sẻ quyền cá nhân.
5. **Không thay đổi giao dịch thật để “thử” ngoại lệ** nếu chưa có thiết kế thử nghiệm và phê duyệt phù hợp; thao tác thử nên ở môi trường an toàn.
6. **Ghi mục đích, người được truy cập, nơi lưu và thời hạn lưu** theo quy định nội bộ.
7. **Trình bày vấn đề ở mức quy trình và kiểm soát**, tránh kết luận về năng lực hay ý định cá nhân chỉ từ vài lần quan sát.

Một hoạt động khảo sát có chất lượng giúp người dùng giải thích vì sao quy trình hiện tại phải dùng cách làm tạm; không biến buổi quan sát thành cuộc truy lỗi cá nhân. Điều này cũng làm tăng độ tin cậy của thông tin mà dự án nhận được.

## 15. Sản phẩm đầu ra của buổi quan sát và liên kết với triển khai ERP

Một bộ hồ sơ khảo sát hữu dụng không dừng ở biên bản “đã phỏng vấn ai”. Ít nhất nên có:

| Tài liệu/đầu ra | Nội dung tối thiểu | Công đoạn ERP sử dụng |
| --- | --- | --- |
| **Danh mục case đã quan sát** | Case ID, lý do chọn, thời kỳ, các hệ thống, vai trò, chứng cứ và giới hạn | Xác nhận phạm vi khảo sát |
| **Bản đồ as-is và các nhánh ngoại lệ** | Điểm bắt đầu/kết thúc, bàn giao, trạng thái, điểm chờ, luồng ngoài hệ thống | Thiết kế quy trình đích, fit–gap |
| **Nhật ký phát hiện** | Sự kiện, chứng cứ, giả thuyết, tác động, người chịu trách nhiệm, mức chắc chắn | Ưu tiên giải quyết khoảng cách và rủi ro |
| **Danh mục dữ liệu và liên kết chứng từ** | Nguồn dữ liệu, khóa tham chiếu, trường quan trọng, chất lượng và nguồn chủ | Mapping, di chuyển và đối soát dữ liệu |
| **Ma trận hệ thống/tích hợp** | Ứng dụng liên quan, hướng đồng bộ, trạng thái lỗi, chủ hệ thống | Thiết kế tích hợp và SIT |
| **Nhật ký quyền và kiểm soát** | Ai làm, ai duyệt, ngoại lệ, bằng chứng và mục tiêu kiểm soát | Thiết kế phân quyền, UAT và kiểm tra SoD |
| **Kho kịch bản nghiệp vụ** | Giao dịch thường, giao dịch ngoại lệ, dữ liệu đầu vào và kết quả mong đợi | SIT/UAT, đào tạo, diễn tập cutover |
| **Biên bản xác nhận** | Chủ quy trình xác nhận phần đúng, phần chưa thống nhất, giả định cần kiểm tra | Phê duyệt phạm vi và quyết định to-be |

### 15.1. Mẫu nhật ký phát hiện có thể tái sử dụng

```text
ID phát hiện:
Quy trình và phạm vi:
Case ID / thời gian quan sát:
Mô tả quy trình theo SOP:
Sự kiện đã quan sát:
Bằng chứng và nguồn:
Lời giải thích từ người thực hiện:
Giả thuyết nguyên nhân (chưa xác nhận):
Tần suất trong mẫu / phương pháp chọn mẫu:
Rủi ro hoặc tác động kinh doanh:
Bộ phận và hệ thống liên quan:
Người sở hữu và người có quyền quyết định:
Mức tin cậy của phát hiện:
Hành động xác minh tiếp theo / hạn hoàn thành:
Liên kết yêu cầu fit–gap, dữ liệu, tích hợp hoặc test case:
Trạng thái xác nhận:
```

Ví dụ điền ngắn:

- **ID:** OBS-P2P-07; **case:** P2P-02.
- **Sự kiện:** PO 100, WMS nhận 70 lần đầu; hóa đơn 100 đến khi còn thiếu 30.
- **Bằng chứng:** PO, hai phiếu nhận và trạng thái đối chiếu hóa đơn được liên kết.
- **Giả thuyết:** quy tắc xử lý hóa đơn đến trước khi nhận đủ chưa được phản ánh rõ ở workflow cũ.
- **Hành động:** chủ quy trình tài chính và kho xác nhận quy định, dung sai và quyền xử lý; tư vấn ERP kiểm tra năng lực chuẩn.
- **Kiểm thử liên quan:** UAT “nhận từng phần và hóa đơn tới trước khi nhận đủ”.

Như vậy, một quan sát trở thành **mạch truy nguyên** từ hiện trạng → khoảng cách → quyết định thiết kế → kịch bản nghiệm thu. Mạch này đặc biệt hữu ích khi xử lý yêu cầu thay đổi hoặc tranh luận về chức năng tại giai đoạn UAT.

## 16. Bài tập thực hành

**Đề bài.** Một doanh nghiệp chuẩn bị khảo sát hiện trạng trước khi triển khai ERP cho bán hàng, kho và kế toán. Trưởng bộ phận bán hàng khẳng định: “Sau khi xác nhận đơn, hàng sẽ được xuất một lần, hóa đơn tạo ngay và số tồn luôn khớp”. Trong khi đó:

- Nhân viên kho cho biết có trường hợp xuất nhiều lần khi thiếu hàng.
- Kế toán đôi lúc nhận phiếu xuất từ kho sau một ngày, phải dùng bảng tính để đối chiếu.
- Nhân viên bán hàng theo dõi đơn chậm qua tin nhắn và không có báo cáo thống nhất.
- Đội IT nói có cơ chế đồng bộ mỗi 30 phút, nhưng chưa cung cấp log thực tế.
- Dự án có quyền kiểm tra một số chứng từ đã ẩn danh và quan sát tác nghiệp trong một tuần, nhưng chưa có quyền xem thông tin cá nhân của khách hàng.

Hãy trả lời:

1. Chọn ít nhất **bốn case** (gồm giao dịch thường và ngoại lệ) để quan sát. Giải thích vì sao cần mỗi case.
2. Lập sơ đồ tối thiểu từ xác nhận đơn bán đến ghi nhận hóa đơn, nêu ba điểm bàn giao và những hệ thống/dữ liệu phải nối với nhau.
3. Đề xuất **ba nguồn chứng cứ độc lập** để xác minh việc “tồn kho luôn khớp” và độ trễ đồng bộ thực tế.
4. Phân biệt **sự kiện đã biết**, **lời kể**, **giả thuyết** và **điểm chưa xác minh** từ dữ kiện đề bài.
5. Tạo ba yêu cầu khảo sát hoặc kịch bản UAT tiềm năng, nhưng ghi rõ điều kiện nào phải được chủ quy trình phê duyệt trước khi đưa vào thiết kế to-be.
6. Nêu cách bảo vệ dữ liệu khi không có quyền xem danh tính khách hàng.

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. Có thể chọn: đơn giao đủ một lần; đơn giao từng phần; đơn có chứng từ kho gửi muộn; đơn bị thay đổi số lượng/hủy hoặc trả hàng. Mỗi case cần mã liên kết và lý do chọn. Một tuần là khoảng quan sát có giới hạn, chưa bảo đảm đại diện cho toàn bộ hoạt động.
2. Một chuỗi: đơn bán xác nhận → kiểm tra/giữ tồn → yêu cầu xuất → kho xác nhận thực xuất → đồng bộ ERP → tạo hóa đơn/hạch toán → đối soát. Các điểm bàn giao gồm bán hàng–kho, kho–hệ thống kế toán và kế toán–bộ phận đối soát; số lượng đặt/giữ/xuất/hóa đơn cần phân biệt.
3. Có thể kiểm tra đơn và phiếu xuất ẩn danh, event WMS/ERP với thời điểm phát–nhận, báo cáo tồn và đối soát theo mã hàng/kho tại cùng mốc; kết hợp người trực tiếp thao tác. Khẳng định “đồng bộ 30 phút” là cấu hình hoặc mô tả của IT, chưa chắc là độ trễ thực tế.
4. **Lời kể:** khẳng định từ trưởng bán hàng, kho, kế toán, IT. **Sự kiện đã biết từ đề bài:** có giới hạn một tuần quan sát và quyền xem chứng từ ẩn danh. **Giả thuyết:** lệch tồn do đồng bộ chậm hoặc nhiều lần xuất. **Chưa xác minh:** độ trễ thực tế, tần suất xuất từng phần, quy tắc tạo hóa đơn và chênh lệch tồn.
5. Ví dụ: kiểm thử xuất từng phần; kiểm thử hệ thống giữ trạng thái đơn còn mở; kiểm thử đối soát số lượng thực xuất với số lượng hóa đơn. Cần chủ quy trình xác nhận quy tắc kinh doanh, điều kiện tạo hóa đơn, quyền xử lý sai lệch và tiêu chí chấp nhận; IT xác minh cách đồng bộ.
6. Dùng case ID ẩn danh, chỉ xem dữ liệu cần thiết, không ghi họ tên/số điện thoại/địa chỉ vào biên bản, quản lý quyền truy cập chứng cứ và không tự ý trích xuất dữ liệu ngoài phạm vi cho phép.

</details>

## 17. Checklist trước khi chốt hiện trạng

- [ ] Phân biệt rõ SOP, lời mô tả, chứng cứ thực tế và quy trình đích.
- [ ] Mỗi luồng khảo sát có phạm vi, điểm bắt đầu/kết thúc và chủ quy trình rõ ràng.
- [ ] Có mẫu giao dịch thường **và** mẫu ngoại lệ, ghi phương pháp chọn để tránh suy rộng sai.
- [ ] Quan sát người thực hiện hoặc truy vết case cụ thể đến khi hoàn tất; không chỉ xem bản demo lý tưởng.
- [ ] Ghi được nguồn dữ liệu, hệ thống, vai trò, thời điểm, chứng từ, bàn giao và thao tác ngoài hệ thống.
- [ ] Kiểm tra tình huống nhận/giao từng phần, sửa, hủy, trả hàng, chờ duyệt và sai lệch khi có liên quan.
- [ ] Tách chứng cứ kiểm chứng với lời kể và giả thuyết chưa xác nhận.
- [ ] Phân tích điểm chờ, làm lại, đồng bộ và đối soát mà không vội quy kết nguyên nhân.
- [ ] Đã kiểm tra giới hạn dữ liệu log, quyền truy cập và cách bảo vệ dữ liệu nhạy cảm.
- [ ] Bản đồ as-is và phát hiện được các chủ quy trình liên quan xem lại.
- [ ] Các phát hiện quan trọng có người sở hữu, mức ưu tiên, hành động xác minh và liên kết fit–gap.
- [ ] Chuyển được biến thể quan sát thành kịch bản SIT/UAT và điều kiện nghiệm thu dự kiến.
- [ ] Đã phân biệt kiểm soát bắt buộc với thao tác thủ công có thể cải tiến.
- [ ] Các quyết định to-be, tùy biến, phân quyền và di chuyển dữ liệu được trình cấp có thẩm quyền sau khi đủ bằng chứng.

**Điểm cần ghi nhớ:** khảo sát hiện trạng ERP có giá trị khi trả lời được **“giao dịch cụ thể thật sự đã đi qua những ai, hệ thống nào và được đối soát ra sao?”**. Quan sát, truy vết chứng từ và đối chiếu dấu vết thực tế giúp phát hiện ngoại lệ mà SOP hoặc workshop dễ bỏ sót. Từ bằng chứng được xác minh, dự án mới có thể quyết định quy trình đích, thiết kế tích hợp và phân quyền, chuẩn bị dữ liệu, xây dựng kịch bản kiểm thử liên phòng ban và triển khai chuyển đổi hệ thống phù hợp với vận hành thật.

