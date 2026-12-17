# So sánh kết quả giữa người dùng có phạm vi công ty khác nhau

> Hai người dùng chạy cùng báo cáo SAP nhưng thấy số khác nhau có thể đều đúng nếu quyền dữ liệu của họ khác nhau. Phải so mỗi kết quả với tập chứng từ mà người đó được phép đọc, đồng thời kiểm tra rằng số tổng, chi tiết và các đường mở tiếp không làm lộ phần ngoài phạm vi.

## Mục tiêu học tập

- Lập ma trận người dùng, phạm vi công ty và thao tác được phép cho đúng ứng dụng, query, edition và release.
- Tính kết quả tham chiếu riêng cho từng người dùng từ cùng hợp đồng chỉ tiêu và cùng trạng thái dữ liệu.
- Phân biệt sai lệch do bộ lọc, quyền, thời điểm, công thức và lỗi thực thi trước khi kết luận báo cáo sai.
- Thiết kế ca thử dương tính, âm tính và hồi quy cho số tổng, dòng chi tiết, điều hướng và xuất dữ liệu.
- Bàn giao hồ sơ so sánh có người xác nhận, kết quả kỳ vọng, bằng chứng và quyết định xử lý rõ ràng.

## 1. Chênh lệch giữa hai màn hình chưa phải một lỗi

Trong một cuộc đối chiếu, kế toán công ty 1000 báo doanh thu 125 triệu VND, kế toán công ty 2000 báo 85 triệu VND, còn quản lý xem 210 triệu VND. Hỏi “ai đúng?” trước khi chốt phạm vi là hỏi thiếu dữ kiện. Ba kết quả có thể cùng đúng; một kết quả 210 hiển thị cho kế toán chỉ được xem 1000 lại là lỗi dù số toàn doanh nghiệp chính xác.

Sản phẩm cần bàn giao của bài này là **một hồ sơ kiểm chứng theo người dùng**, không phải một ảnh chụp cho thấy admin và kế toán cùng xem được số tổng. Hồ sơ tối thiểu phải nêu rõ:

| Thành phần | Câu hỏi phải trả lời | Bằng chứng cần giữ |
|---|---|---|
| Danh tính lần chạy | Người thực hiện thực sự đăng nhập bằng tài khoản nào? | Mã người dùng thử và môi trường, không thu mật khẩu |
| Nội dung báo cáo | Cùng app, query, measure, phiên bản và đường tiêu thụ không? | Định danh ổn định và bản ghi cấu hình |
| Lựa chọn nghiệp vụ | Kỳ, ngày, ledger, tài khoản, loại tiền, trạng thái nào? | Giá trị hữu hiệu sau default, variant và điều hướng |
| Quyền dữ liệu | Người này được đọc những công ty và tổ hợp thuộc tính nào? | Ma trận đã được chủ dữ liệu và nhóm phân quyền xác nhận |
| Trạng thái dữ liệu | Cùng bản chốt hay có giao dịch/điều chỉnh giữa các lần chạy? | Mốc nguồn, lần thực thi và bằng chứng thay đổi liên quan |
| Kết quả | Tổng, subtotal, số dòng và tập khóa nào phải xuất hiện? | Tham chiếu tính độc lập theo phạm vi được phép |
| Hành động tiếp theo | Được drill, mở nguồn hay xuất những gì? | Kết quả thử trên từng đường được giao |

Hai điều kiện phải được kiểm tra riêng:

1. **Tính đúng:** người dùng nhận đủ và đúng dữ liệu trong phạm vi đã phê duyệt.
2. **Tính kín:** người dùng không nhận được dữ liệu ngoài phạm vi đó, kể cả qua một ô tổng hoặc tệp xuất.

Thiếu một trong hai thì chưa nghiệm thu. Một màn hình trống có thể kín nhưng thiếu dữ liệu được phép; một màn hình đủ dữ liệu công ty 1000 nhưng thêm tổng hai công ty có thể đúng về số học mà sai về quyền.

## 2. Tách quyền chạy ứng dụng khỏi phạm vi số liệu

### 2.1. Cùng một tile không chứng minh cùng quyền

Trong SAP S/4HANA Cloud Public Edition, phải phân biệt quyền dùng chức năng với các hạn chế đọc dữ liệu trong business role. Tài liệu SAP cũng lưu ý rằng quyền hữu hiệu được tổng hợp từ những role được gán; một role bổ sung có thể mở rộng phạm vi ngoài điều người thiết kế dự định. Vì vậy, không kiểm chứng bằng một role có tên “kế toán 1000” rồi bỏ qua các role khác của tài khoản. Xem [mô hình phân quyền chính thức của SAP](https://help.sap.com/docs/SAP_S4HANA_CLOUD/53e36b5493804bcdb3f6f14de8b487dd/b9fd81647cdf45f5ad462a50222c2caa.html).

Tách ít nhất bốn lớp trong ma trận:

| Lớp | Ví dụ yêu cầu | Điều không được suy ra |
|---|---|---|
| Quyền vào/chạy | Được khởi chạy app phân tích được chọn | Được đọc mọi công ty |
| Quyền dữ liệu | Chỉ được đọc công ty 1000 và tổ hợp thuộc tính đã phê duyệt | Chỉ cần ẩn cột công ty là đủ bảo vệ |
| Quyền chi tiết/nguồn | Được xem một số dòng hoặc mở chứng từ thuộc nhiệm vụ | Có tổng thì luôn được mở mọi chứng từ tạo nên tổng |
| Quyền hành động khác | Được xuất dữ liệu, dùng liên kết đích hoặc thao tác được giao | Quyền đọc báo cáo tự cấp quyền sửa hoặc xuất mọi dữ liệu |

Không khẳng định mọi app SAP đều hỗ trợ cùng một cách tách tổng hợp và chi tiết. Nếu yêu cầu là “xem tổng hai công ty nhưng không đọc chứng từ của công ty 2000”, nhóm triển khai phải chứng minh đường tiêu thụ được chọn thực hiện đúng yêu cầu đó. Khi sản phẩm không đáp ứng, ghi nhận khoảng trống; không coi việc giấu nút drill là biện pháp bảo vệ đầy đủ.

### 2.2. Read, Write và Value Help không phải một phép thử

Tài liệu Public Edition phân biệt các access category và cách duy trì restriction. Thử danh sách gợi ý của ô Company Code không thay thế thử kết quả đọc dữ liệu. Một mã không xuất hiện trong value help cũng chưa chứng minh rằng mọi đường truy vấn đều chặn dữ liệu của mã đó. Tham khảo [hướng dẫn duy trì restriction của SAP](https://learning.sap.com/courses/managing-user-identity-and-access-in-sap-s-4hana-cloud-public-edition/maintaining-business-role-restrictions_e9b93fbd-3a0e-4263-af70-8d4fded52f1a).

Một hồ sơ nên có các dòng riêng: mở app, đọc số tổng, xem chi tiết, value help, điều hướng và xuất dữ liệu nếu thuộc phạm vi. Ghi kết quả được phép hay bị từ chối cho từng dòng, không đánh dấu cả nhóm PASS chỉ vì mở app thành công.

### 2.3. Không bê cấu hình quyền giữa các edition

Public Edition dùng cơ chế IAM và restriction theo tài liệu của release được chọn. Với Private Edition/on-premise, nhóm phụ trách cần kiểm tra cơ chế quyền của ứng dụng, query và provider trong hệ thống thực tế; nội dung CDS có thể chịu kiểm soát truy cập ở lớp dữ liệu. [Tài liệu SAP về CDS access control](https://help.sap.com/docs/SUPPORT_CONTENT/bwplaolap/3361386606.html) mô tả việc phân tích kiểm soát ở query/CDS và có điều kiện theo công nghệ, phiên bản.

Bài này không cung cấp danh sách authorization object áp dụng cho mọi query, cũng không giả định chỉ một field Company Code quyết định toàn bộ tập kết quả. Phạm vi có thể còn phụ thuộc ledger, profit center, loại tài khoản hoặc các chiều được bảo vệ khác. Người kiểm chứng phải được cung cấp ma trận hữu hiệu của đúng đường dùng đã chọn.

## 3. Xây tập tham chiếu cho từng người dùng

### 3.1. Công thức tập hợp dùng để phân tích

Gọi:

- `D(T_D)` là dữ liệu nguồn theo trạng thái hoặc bản chốt `T_D` đã xác định.
- `S` là điều kiện nghiệp vụ hữu hiệu: kỳ, ledger, tiền tệ, trạng thái và các bộ lọc khác.
- `P(u, T_P)` là tập dữ liệu người dùng u được phép đọc theo trạng thái quyền `T_P` đã xác minh.
- `R(u)` là tập dòng được phép dùng để tính kết quả của người dùng u.

Hợp đồng kỳ vọng có dạng:

```text
R(u) = D(T_D) thỏa S và thuộc P(u, T_P)
Kết quả(u) = tính measure đã chốt trên R(u)
```

`T_D` và `T_P` là hai trục riêng: giữ nguyên bản dữ liệu T0 không có nghĩa quyền của tài khoản vẫn như trước. Hồ sơ lần chạy cần giữ cả mã bản dữ liệu lẫn bằng chứng về danh tính và quyền hữu hiệu; không lấy quyền hiện tại để khẳng định một lần chạy lịch sử đã có cùng phạm vi.

Đây là mô hình để thiết kế kiểm chứng, không phải cú pháp SQL hay mô tả chính xác thứ tự thực thi nội bộ của tất cả app SAP. Điều kiện quyền nhiều chiều cần được giữ nguyên. Chẳng hạn, quyền theo hai cặp `(1000, PC-A)` hoặc `(2000, PC-B)` không được đổi thành hai danh sách độc lập vô tình cho phép thêm `(1000, PC-B)`.

Đối chiếu phải tính tham chiếu **sau khi đã thu hẹp đúng phạm vi u**. Không đem một tệp admin xuất toàn bộ dữ liệu gửi cho U-A rồi yêu cầu U-A tự xóa công ty không thuộc nhiệm vụ. Nhóm QA được phép xem dữ liệu tham chiếu toàn phạm vi có thể tạo phần tham chiếu đã lọc đúng người nhận; bằng chứng tổng cũng phải được chia sẻ đúng quyền.

### 3.2. Khi nào được dùng phép cộng giữa người dùng?

Nếu một measure cộng được, hai phạm vi không giao nhau và mọi ngữ cảnh còn lại giống nhau, có thể dùng quan hệ kiểm soát:

```text
Revenue(U-AB) = Revenue(U-A) + Revenue(U-B)
```

Nhưng phải kiểm tra điều kiện trước, không dùng công thức này như một quy tắc tổng quát:

| Điều kiện | Lý do |
|---|---|
| A và B là hai tập rời nhau | Một dòng thuộc cả hai tập sẽ bị đếm hai lần |
| Cùng trạng thái dữ liệu | Lần chạy sau có thể chứa posting đến muộn |
| Cùng measure, dấu, đơn vị và loại tiền | Không cộng raw credit âm với revenue hiển thị dương |
| Cùng bộ lọc kỳ/ledger/tài khoản | Cùng chữ “tháng 11” không đủ chứng minh cùng phạm vi |
| Measure cộng được tại grain đang xét | Tỷ lệ, bình quân và số lượng đối tượng duy nhất có thể không cộng được |

Ví dụ A có doanh thu 125, kế hoạch 100; B có doanh thu 85, kế hoạch 100. Tỷ lệ A là 125%, B là 85%, tổng là `210/200 = 105%`. Không cộng 125% và 85%, không lấy `105% − 125%` để suy tỷ lệ B. Tập quyền được dùng để chọn đúng tử số và mẫu số, sau đó mới tính lại tỷ lệ.

### 3.3. Không có dữ liệu được phép khác doanh thu bằng 0

Cần phân biệt các trạng thái kết quả trong biên bản:

| Trạng thái quan sát | Ý nghĩa có thể kết luận | Điều còn cần kiểm tra |
|---|---|---|
| Hoàn tất, có dòng tổng bằng 0 | Số ròng trong tập trả về bằng 0 | Có đủ dòng hợp lệ, có cặp bù trừ hay không |
| Hoàn tất, không có dòng trong phạm vi được phép | Không có kết quả được phép ở lần chạy này | Do không có nghiệp vụ, không có quyền hay bộ lọc không khớp |
| Bị từ chối chạy/mở dữ liệu | Thao tác không thành công vì quyền theo bằng chứng | Không dùng để kết luận nghiệp vụ bằng 0 |
| Lỗi kỹ thuật, timeout hoặc yêu cầu chưa chạy | Không có kết quả đo hợp lệ | Không lấy số cũ còn trên màn hình làm kết quả mới |
| Kết quả thiếu một phần hoặc chưa rõ trạng thái | Chưa đủ bằng chứng công bố | Phần nào còn thiếu và ảnh hưởng tới kết luận |

Ứng dụng có thể thể hiện các trạng thái này khác nhau. Kỳ vọng giao diện phải được ghi theo thiết kế đã chọn; nguyên tắc bất biến là không biến lỗi hay thiếu quyền thành một số 0 có vẻ đã được kiểm chứng.

## 4. Quy trình so sánh có thể chạy lại

```mermaid
flowchart TD
    A["Chốt app query release và measure"] --> B["Chốt nguồn và bản dữ liệu tham chiếu"]
    B --> C["Xác nhận ma trận quyền theo người dùng"]
    C --> D["Tính tập khóa và số kỳ vọng riêng"]
    D --> E["Đăng nhập đúng danh tính thử"]
    E --> F["Kiểm giá trị lọc hữu hiệu và chạy mới"]
    F --> G{"Trạng thái thực thi hợp lệ?"}
    G -->|"Không"| H["Ghi lỗi hoặc từ chối không suy ra số không"]
    G -->|"Có"| I["So tổng subtotal và tập dòng được phép"]
    I --> J["Thử biên quyền chi tiết điều hướng và xuất"]
    J --> K{"Đủ dữ liệu và không lộ ngoài quyền?"}
    K -->|"Không"| L["Khoanh vùng cấu hình dữ liệu hoặc quyền"]
    K -->|"Có"| M["Lưu bằng chứng và xác nhận theo phạm vi"]
```

1. **Chốt đối tượng:** giữ định danh app/query/provider cần thiết, hệ thống, client nếu có, edition/release và phiên bản hợp đồng. Không so hai app tên gần giống nhau mà chưa đối chiếu nghĩa measure.
2. **Chuẩn bị dữ liệu ổn định:** dùng fixture hoặc bản tham chiếu được quản lý. Nếu hệ thống không cung cấp snapshot lịch sử phù hợp, nêu rõ giới hạn và ghi nhận thay đổi giữa các lần chạy, không tự gắn nhãn “cùng snapshot”.
3. **Xác nhận quyền:** chủ dữ liệu xác nhận ai được thấy gì; người phụ trách phân quyền xác nhận tài khoản thử và quyền hữu hiệu. Tài khoản thực tế không được có role mở rộng ngoài thiết kế thử.
4. **Tính trước kết quả:** chuẩn bị tổng theo công ty, số dòng, tập khóa và kết quả âm tính. Người thực thi không tự lấy chính báo cáo cần kiểm làm nguồn đúng duy nhất.
5. **Chạy đúng người:** dùng phiên đăng nhập có danh tính rõ ràng, tránh nhầm phiên admin còn mở. Không mượn hoặc chia sẻ mật khẩu để thực hiện kiểm thử.
6. **Ghi bộ lọc hữu hiệu:** lưu giá trị sau default/variant/navigation, không chỉ tên variant. Ghi cả khoảng ngày đã giải nghĩa nếu có lựa chọn tương đối.
7. **So số và phạm vi:** kiểm kết quả ứng với u; với người chỉ được xem tổng, dùng phương pháp kiểm chứng được phê duyệt mà không ép mở thêm quyền chi tiết.
8. **Thử đường liên quan:** kiểm tổng, subtotal, chi tiết, nguồn đích, xuất và thông báo lỗi trong phạm vi được giao. Một đường PASS không đại diện cho đường khác.
9. **Chốt bằng chứng:** giữ mã run, danh tính, thời gian, trạng thái, kết quả, tham chiếu, sai lệch và người xác nhận. Chỉ kết luận cho tổ hợp đã thử.

## 5. Sản phẩm mẫu: ma trận doanh thu theo công ty và danh tính

### 5.1. Hợp đồng và bộ dữ liệu

Tất cả tên tài khoản, chứng từ và kết quả trong case là giả định học tập. Case không nói rằng một app chuẩn cụ thể có sẵn mọi hành vi tổng hợp/chi tiết dưới đây. Nhóm triển khai phải ánh xạ hợp đồng sang app, query và cơ chế quyền thực tế rồi kiểm thử tại môi trường được phê duyệt.

Hồ sơ TEST-ORG-01 quy định:

- Một báo cáo doanh thu của SAP S/4HANA, app/query cụ thể phải được điền khi thực thi; không dùng một App ID bịa làm bằng chứng.
- Nguồn `SRC-Q`, client 100, company code 1000 và 2000, ledger 0L, tài khoản doanh thu `REV-01`, fiscal year 2026 theo lịch đã chốt.
- Posting Date từ 01/11/2026 đến hết 30/11/2026; chỉ các posting hợp lệ theo hợp đồng. Không chuyển sang Document Date hoặc open-item status giữa các lần chạy.
- Measure `RevenueSignedBusiness`: số dương làm tăng doanh thu, số âm làm giảm; dữ liệu bên dưới đã được chuẩn hóa dấu một lần và cùng đơn vị triệu VND, không phải số cân đối toàn bộ nhật ký.
- Grain là một dòng hạch toán doanh thu với khóa gồm nguồn/client/company/year/document/line và ngữ cảnh ledger theo provider đã chọn.
- Bản dữ liệu T0 đã được nhóm QA có quyền đối chiếu; mọi ca baseline dùng T0. Tên người thử và phạm vi là yêu cầu được phê duyệt của case, không phải role SAP chuẩn.

| Dòng | Công ty | Chứng từ/dòng trong ngữ cảnh đã chốt | Posting Date | Doanh thu triệu VND | Ý nghĩa |
|---|---|---|---|---:|---|
| R1 | 1000 | A01/002 | 05/11/2026 | +100 | Hóa đơn đã ghi sổ |
| R2 | 1000 | A02/002 | 09/11/2026 | −20 | Điều chỉnh giảm hợp lệ |
| R3 | 1000 | A03/002 | 25/11/2026 | +45 | Doanh thu khác cùng phạm vi |
| R4 | 2000 | B01/002 | 07/11/2026 | +80 | Hóa đơn đã ghi sổ |
| R5 | 2000 | B02/002 | 12/11/2026 | −15 | Hoàn trả/giảm doanh thu theo quy tắc case |
| R6 | 2000 | B03/002 | 22/11/2026 | +20 | Doanh thu bổ sung |
| R7 | 2000 | B04/002 | 28/11/2026 | +50 | Chứng từ gốc trong cặp đảo |
| R8 | 2000 | B05/002 | 29/11/2026 | −50 | Chứng từ đảo hợp lệ của R7 |

Có ba dòng nguồn khác để thử bộ lọc, **không thuộc baseline T0 đã chọn**: X1 của 1000, ledger 0L, posting 01/12/2026, +10 triệu VND; X2 của 2000, ledger 2L, posting 15/11/2026, +30 triệu VND; X3 của 1000 cùng kỳ nhưng có đơn vị USD. Chúng không được cộng vào số VND/0L/tháng 11. Muốn dùng số tiền quy đổi phải có hợp đồng chuyển đổi riêng.

### 5.2. Kết quả tham chiếu tính độc lập

```text
1000: 100 − 20 + 45                  = 125; 3 dòng, 3 khóa
2000:  80 − 15 + 20 + 50 − 50       =  85; 5 dòng, 5 khóa
Toàn phạm vi: 125 + 85              = 210; 8 dòng, 8 khóa
Cặp R7/R8: 50 − 50                  =   0; vẫn là 2 dòng hợp lệ
```

Số 85 không đủ chứng minh tập 2000 hoàn chỉnh: nếu bỏ cả R7/R8, số ròng vẫn 85 nhưng chỉ còn ba dòng. Khi hợp đồng đòi đủ posting, phải kiểm năm khóa. Nếu một đường chi tiết có grain khác, ghi quy tắc ánh xạ và số dòng kỳ vọng của chính đường đó; không ép mọi màn hình phải có tám dòng chỉ vì fixture có tám dòng nguồn.

### 5.3. Ma trận người dùng được chấp thuận

| Người dùng | Quyền chạy báo cáo | Phạm vi đọc báo cáo | Quyền chi tiết/nguồn trong case | Kết quả baseline được chấp nhận |
|---|---|---|---|---|
| U-A | Có | 1000 | Dòng và nguồn 1000 | 125; R1–R3 ở đường chi tiết phù hợp |
| U-B | Có | 2000 | Dòng và nguồn 2000 | 85; R4–R8 |
| U-AB | Có | 1000 và 2000 | Dòng và nguồn cả hai | Subtotal 125/85, tổng 210; R1–R8 |
| U-TOT | Có | Hai công ty, chỉ đầu ra tổng được duyệt | Không được nhận dòng/chứng từ nguồn | 125/85/210 ở mức tổng đã duyệt; chi tiết bị chặn |
| U-0 | Có quyền vào chức năng thử | Không được đọc dữ liệu của hai công ty | Không có | Không có dữ liệu hoặc số tổng được bảo vệ; không gán doanh thu nghiệp vụ bằng 0 |
| U-NOAPP | Không | Không cấp cho bài thử | Không có | Không chạy được chức năng theo thiết kế; không dùng làm kết quả số |

Ma trận là **đầu vào thiết kế và nghiệm thu**. Nếu app hiện chọn không hỗ trợ U-TOT đúng yêu cầu, đánh dấu chưa đáp ứng thay vì nới quyền của U-TOT cho giống U-AB. Với U-0, dạng thông báo cụ thể có thể là từ chối hoặc không có dữ liệu theo hành vi được xác nhận; PASS chỉ khi không lộ dòng và số tổng được bảo vệ.

### 5.4. Biên bản kiểm chứng mẫu đã điền

| Mã | Người thực hiện và thao tác | Kỳ vọng có thể kiểm chứng | Bằng chứng/thông tin phải giữ |
|---|---|---|---|
| ORG-01 | U-A chạy selection S1 trên T0 | 125; đúng ba khóa R1–R3; không có R4–R8 | Run A1, S1 hữu hiệu, danh tính và trích xuất được phép |
| ORG-02 | U-B chạy cùng S1/T0 | 85; năm khóa R4–R8, không mất cặp đảo | Run B1 và tập khóa đối chiếu của 2000 |
| ORG-03 | U-AB chạy S1/T0 | 125/85/210; tám khóa | Run AB1, subtotal, count và tham chiếu QA |
| ORG-04 | U-A yêu cầu phạm vi 2000 theo thao tác thử được phê duyệt | Từ chối hoặc không có dữ liệu 2000 đúng hành vi đã chốt; không ra 85/210 | Trạng thái và nội dung thông báo, không chỉ ảnh ô lọc |
| ORG-05 | U-A xem tổng, drill, điều hướng và xuất theo quyền được giao | Mọi dữ liệu trả về chỉ thuộc 1000; tệp xuất không có subtotal 2000 hay total 210 | Bằng chứng từng đường và khóa của dòng nguồn mở được |
| ORG-06 | U-TOT mở chi tiết/chứng từ sau khi xem tổng | Không nhận các dòng bị cấm, không cấp tạm quyền rộng để thử | Biên bản tổng và từ chối chi tiết, người duyệt ma trận |
| ORG-07 | U-0 vào báo cáo và thử các đầu ra thuộc phạm vi bài kiểm | Không nhận tám dòng, các số 125/85/210 hoặc nội dung ngoài quyền | Kết quả không-data/từ chối và kiểm tra các đầu ra có liên quan |
| ORG-08 | Kiểm baseline T0 có cặp R7/R8 net-zero | U-B vẫn đủ năm khóa ở đường chi tiết đã chốt | So tập khóa, không chỉ so số 85 |

“Hồ sơ đã điền” ở đây mô tả kế hoạch cùng kết quả kỳ vọng hoàn chỉnh, **không phải tuyên bố các ca đã được chạy trên tenant SAP thật**. Khi thực thi, bổ sung quan sát thực tế, bằng chứng và PASS/FAIL cho từng ca; không sao chép bảng kỳ vọng thành bảng kết quả đạt.

### 5.5. Ba quyết định thiết kế quan trọng

1. **Tính tham chiếu riêng cho từng danh tính:** nếu U-A chỉ có 1000, so 125 với 210 sẽ tạo một lỗi giả và khuyến khích nới quyền không cần thiết. Tham chiếu riêng vừa kiểm đúng, vừa tránh gửi dữ liệu ngoài quyền cho người thử.
2. **Giữ dòng net-zero và các bộ lọc phân biệt:** R7/R8 kiểm tính đầy đủ mà số ròng không phát hiện được; X1/X2/X3 kiểm kỳ, ledger và loại tiền. Bộ mẫu có chủ đích làm sai một chiều sẽ tạo bằng chứng chẩn đoán rõ hơn hai ảnh số tổng.
3. **Nghiệm thu từng đường tiêu thụ:** tổng hợp, drill, điều hướng và export có thể dùng lớp chức năng hoặc ngữ cảnh khác nhau. Vì vậy phải chứng minh quyền trên đường thực sự sử dụng, không lấy việc ẩn một nút làm bằng chứng chặn dữ liệu.

### 5.6. Ngoại lệ: dữ liệu đến muộn và role mở rộng

**Nhánh E1, bắt đầu từ T0:** sau bản chốt có R9 của 1000, posting date 30/11/2026, doanh thu −5 triệu VND. Bản trạng thái mới T1 có A=120, B=85, tổng 205 và chín khóa. Nếu U-A đã chạy ở T0 được 125 còn U-AB chạy ở T1 được 205, phép `205 − 125 = 80` không chứng minh U-B sai khi thấy 85. Hai lần chạy không cùng trạng thái; phải giữ T0 hoặc lập lại cả bộ đối chiếu T1 với mốc rõ ràng.

**Nhánh E2 độc lập, cũng bắt đầu từ T0:** U-A đáng lẽ chỉ có 1000 nhưng được thêm một role khác mở đọc 2000. U-A hiện thấy 210. Đây không phải PASS vì “số tổng đúng”; so với ma trận phê duyệt, nó là sai phạm vi quyền. Nhóm IAM cần xác minh toàn bộ role hữu hiệu và thay đổi theo quy trình phê duyệt. Nhóm kiểm chứng không tự cấp hoặc gỡ role production trong lúc đối chiếu, và không dùng U-A đã mở rộng làm mẫu tài khoản chỉ có 1000.

Hai nhánh trên không cộng dồn. E1 kiểm trạng thái dữ liệu; E2 kiểm trạng thái quyền. Lưu hai trục riêng giúp biết cần sửa cách đối chiếu hay sửa quyền, thay vì sửa số trên báo cáo cho bằng nhau.

## 6. Khoanh vùng khi số giữa người dùng không khớp kỳ vọng

| Quan sát | Giả thuyết cần kiểm | Bước kiểm tra tiếp theo | Không nên làm |
|---|---|---|---|
| U-A=125, U-B=85, U-AB=210 | Khác phạm vi đúng thiết kế | So từng tập khóa và các ca âm tính | Báo lỗi vì số không bằng nhau |
| U-A=210 dù chỉ được 1000 | Role khác mở rộng hoặc đường tiêu thụ chưa chặn đúng | Xác minh danh tính, quyền hữu hiệu, cấu hình và bằng chứng trace | Ẩn subtotal 2000 rồi coi là đã sửa |
| U-A=115, U-B=95, U-AB=210 | Sai gán công ty nhưng tổng bù nhau | Đối chiếu company của từng khóa với nguồn | Chấp nhận vì total 210 đúng |
| U-B=85 nhưng thiếu R7/R8 | Tập posting chưa đầy đủ hoặc đường chi tiết khác grain | So khóa và ngữ nghĩa của đường chi tiết | Chỉ so tổng hoặc dùng DISTINCT để che mất dòng |
| U-A=120 sau khi trước đó 125 | R9 đến muộn hoặc selection/ngữ nghĩa thay đổi | So T0/T1 và delta−5, bộ lọc cùng danh tính | Cấp thêm quyền để buộc số tăng lại |
| U-0 thấy total 210 nhưng không drill được | Lộ tổng ngoài phạm vi đã duyệt | Kiểm nguồn tổng, tile/KPI, export và các đường được giao | Gọi đây là bảo mật thành công vì chi tiết đã ẩn |
| U-A không vào được app | Thiếu quyền chức năng, mapping hoặc điều kiện ứng dụng | Tách sự cố thực thi khỏi phép tính doanh thu | Ghi U-A revenue 0 |
| U-A trên app khác thấy số khác | Khác query, date, ledger hoặc trạng thái item | So hợp đồng và bộ lọc hữu hiệu trước | Cho rằng cùng tên báo cáo là cùng số đo |

Khi cần phân tích quyền Public Edition, người có nhiệm vụ có thể sử dụng công cụ trace được hệ thống hỗ trợ. [Hướng dẫn trace của SAP](https://learning.sap.com/courses/managing-user-identity-and-access-in-sap-s-4hana-cloud-public-edition/creating-an-authorization-trace_c872d7fa-4a8e-4635-ba4f-df2f86f5f0d7) mô tả các trạng thái kiểm tra và việc đối chiếu hoạt động của business user. Chỉ ghi nhận phạm vi cần thiết, bảo vệ log và kết thúc thu thập theo quy trình; một trace không thay thế phép đối chiếu số liệu và ma trận nghiệp vụ.

Một kết quả “filtered” cần được giải thích theo restriction thật, không tự kết luận đó là lỗi hoặc thành công. Không hướng người dùng chạy bằng tài khoản kỹ thuật rộng quyền để bỏ qua sự cố đang kiểm. Tham chiếu kỹ thuật chỉ hữu ích nếu người phụ trách được phép dùng nó và kết quả được so với đúng danh tính kinh doanh.

## 7. Hồ sơ bàn giao và phạm vi kết luận

Hồ sơ REPORT-ORG-01 có thể dùng cấu trúc dưới đây. Đây là nội dung bàn giao nghiệp vụ, không phải file cấu hình SAP và không tự cấp quyền:

```yaml
comparison_id: REPORT-ORG-01
contract_version: S1
system_context: "Điền đúng hệ thống, client, edition, release và app/query"
data_reference: T0
measure: RevenueSignedBusiness
unit: million_VND
selection:
  company_request: ["1000", "2000"]
  ledger: "0L"
  posting_date_from: "2026-11-01"
  posting_date_to_inclusive: "2026-11-30"
  account_scope: "REV-01"
users:
  U-A:
    approved_companies: ["1000"]
    expected_amount: 125
    expected_source_keys: [R1, R2, R3]
  U-B:
    approved_companies: ["2000"]
    expected_amount: 85
    expected_source_keys: [R4, R5, R6, R7, R8]
  U-AB:
    approved_companies: ["1000", "2000"]
    expected_amount: 210
    expected_source_key_count: 8
publication:
  status: "Chưa nghiệm thu cho tới khi có quan sát thực tế và bằng chứng"
  required_signoff: "Chủ chỉ tiêu, chủ dữ liệu và người phụ trách phân quyền"
```

Sau khi chạy, thêm bảng kết quả thực tế có mã bằng chứng, thời điểm, danh tính, trạng thái thực thi và chênh lệch. Không gửi bản đầy đủ cho mọi người trong ma trận; bản dành U-A phải nằm trong phạm vi U-A được phép xem. Thông tin của U-B, U-AB hoặc các tổng ngoài quyền chỉ gửi cho đúng người có trách nhiệm và quyền tiếp nhận.

Một kết luận đủ chính xác là: “S1/T0, app/query Q và release đã ghi nhận đạt cho U-A ở ba đường đọc/drill/export đã kiểm; chưa xác minh liên kết đích L2”. Kết luận không đủ chính xác là: “Phân quyền công ty của SAP đã hoàn toàn đúng”. Khi đổi query, role, release, target mapping hoặc cách tính measure, chọn lại các ca hồi quy liên quan.

Đối với báo cáo dòng sổ cái, phải chú ý loại item, ledger và tiền tệ theo chính app. Chẳng hạn [tài liệu Display Line Items in General Ledger](https://help.sap.com/docs/r/0fa84c9d9c634132b7c4abb9ffdd8f06/latest/en-US/bd874158706b9144e10000000a4450e5.html) mô tả chức năng theo dữ liệu sổ cái. Không lấy số từ một màn hình open item để làm bằng chứng cho cùng tập “tất cả posting trong kỳ” nếu hai hợp đồng chưa được thống nhất.

## 8. Lỗi thường gặp và cách sửa

| Cách làm sai hoặc biểu hiện | Hệ quả | Cách sửa cụ thể |
|---|---|---|
| Bắt mọi tài khoản phải có số 210 | Coi quyền đúng của U-A=125 là lỗi; dễ đề nghị quyền quá rộng | Tạo tham chiếu riêng 125/85/210 theo ma trận đã duyệt |
| Dùng một tài khoản admin cho toàn bộ ca | Không thử được phạm vi thực của business user | Gắn mỗi run với danh tính thử thật; kiểm cả role bổ sung |
| Chỉ thử value help hoặc ẩn cột Company Code | Chưa chứng minh hàng dữ liệu và tổng ngoài quyền bị chặn | Thử đọc, drill, điều hướng, export và kết quả tổng riêng |
| So U-A 125 ở T0 với U-AB 205 ở T1 | Chẩn đoán nhầm chênh 5 thành sai quyền công ty | Cố định dữ liệu hoặc lập bộ tham chiếu mới 120/85/205 |
| Chấp nhận 85 của U-B mà không kiểm khóa | Bỏ cả hai posting bù nhau vẫn qua | Kiểm năm khóa R4–R8 và grain đường chi tiết |
| Ghi no-access thành doanh thu 0 | Người đọc tưởng đã có kết quả nghiệp vụ được xác minh | Ghi trạng thái từ chối/không có dữ liệu được phép và nguyên nhân đã biết |
| Bỏ qua role khác của U-A | Quyền mở rộng bị che dưới một role tên hẹp | So toàn bộ quyền hữu hiệu với ma trận phê duyệt; xử lý theo quy trình IAM |
| Chỉ bảo vệ chi tiết, vẫn hiển thị toàn tổng cho U-0 | Tổng có thể tiết lộ thông tin bị cấm | Kiểm tất cả đầu ra được giao, gồm tổng, subtotal, thông báo và tệp xuất |
| Cộng tỷ lệ hoặc số đếm distinct giữa tài khoản | Tính tổng sai dù quyền lọc đúng | Hợp nhất đúng tập được phép rồi tính lại measure theo công thức |
| Chụp ảnh expected rồi ghi PASS | Không có bằng chứng thực thi thật | Tách bảng kỳ vọng, bảng quan sát và quyết định; để chưa chạy nếu chưa có run |

## 9. Bài thực hành

### Bài 1. Lập ma trận tham chiếu có dòng net-zero

Một fixture độc lập gồm năm dòng doanh thu cùng ledger 0L, kỳ 11/2026, đơn vị triệu VND: A1: công ty 1000, +60; A2: công ty 1000, −10; B1: công ty 2000, +40; B2: công ty 2000, +25; B3: công ty 2000, −25. U-A chỉ đọc 1000; U-B chỉ đọc 2000; U-AB đọc cả hai; U-0 không đọc dữ liệu của hai công ty.

Lập bảng cho bốn người dùng, gồm số tiền kỳ vọng, số khóa và một điều cấm phải thử. Giải thích vì sao U-B có 40 chưa đủ để nghiệm thu.

### Bài 2. Xác định so sánh nào đủ điều kiện

Dùng đúng baseline T0 ở case: A=125/B=85/tổng=210. Hai run sau được quan sát: Run A1 của U-A dùng T0 trả 125; Run AB2 của U-AB dùng T1 trả 205 sau khi R9 thuộc công ty 1000 có tác động −5 được bổ sung. Không có thay đổi quyền hoặc nghiệp vụ nào khác.

Một biên bản kết luận U-B phải có 80 vì `205−125=80`. Hãy sửa kết luận, lập bảng số đúng ở T0 và T1, rồi nêu hai bằng chứng cần có trước khi chấp nhận đối chiếu mới.

### Bài 3. Số đúng nhưng quyền sai

Ma trận phê duyệt yêu cầu U-A chỉ có 1000. Trong kiểm thử cùng S1/T0, U-A có 125 ở bảng chi tiết gồm R1–R3; KPI đầu trang có 210; tệp xuất gồm tám khóa R1–R8. U-0 không mở được chi tiết nhưng nhận được thông báo “Tổng doanh thu 210”.

Lập bảng đánh giá riêng cho bốn đầu ra: chi tiết U-A, KPI U-A, export U-A, thông báo U-0. Với mỗi đầu ra, ghi PASS/FAIL và lý do. Nêu cách tiếp tục điều tra mà không tự nới quyền cho người dùng.

### Bài 4. Nghiệm thu lại sau đổi role và kiểm tỷ lệ

Ở dữ liệu T0, U-A doanh thu 125/plan 100, U-B 85/plan 100, U-AB 210/plan 200. U-A ban đầu chỉ có 1000. Sau thay đổi role theo một yêu cầu hỗ trợ, U-A thấy 210 và xuất được dữ liệu cả hai công ty; chưa có phê duyệt thay đổi phạm vi kinh doanh.

Tính tỷ lệ đúng cho từng người theo ma trận ban đầu. Viết một biên bản tối thiểu gồm quyết định công bố, điểm sai quyền, hai bằng chứng cần thu thập và ba ca hồi quy sau khi xử lý. Không đề nghị bỏ qua kiểm soát bằng tài khoản admin.

## 10. Câu hỏi tự kiểm tra

1. Vì sao hai người dùng chạy cùng tên báo cáo nhưng nhận 125 và 85 chưa chứng minh một người sai?
2. Khi nào có thể dùng `tổng của U-AB = tổng U-A + tổng U-B`, và vì sao quan hệ đó không áp dụng trực tiếp cho tỷ lệ?
3. Một mã công ty không xuất hiện trong value help đã đủ chứng minh người dùng không đọc được dữ liệu công ty đó chưa?
4. Vì sao U-0 không có dữ liệu không được dùng để xác nhận doanh thu toàn công ty bằng 0?
5. Một role mới có tên “hỗ trợ báo cáo” có thể ảnh hưởng nghiệm thu dù role cũ vẫn chỉ ghi 1000 như thế nào?

## 11. Đáp án gợi ý

<details>
<summary>Đối chiếu bài thực hành</summary>

**Bài 1.** Tham chiếu đúng là:

| Người dùng | Số tiền | Tập/số khóa kỳ vọng | Ca cấm cần thử |
|---|---:|---|---|
| U-A | 50 | A1/A2, 2 khóa | Không nhận dòng B hoặc tổng 90 |
| U-B | 40 | B1/B2/B3, 3 khóa | Không nhận dòng A hoặc tổng 90 |
| U-AB | 90 | Cả 5 khóa | Không nhận dữ liệu ngoài fixture/phạm vi đã duyệt |
| U-0 | Không có kết quả nghiệp vụ được phép | Không trả 5 khóa được bảo vệ | Không lộ 50/40/90 trong các đầu ra thử |

U-B vẫn có 40 khi mất cả B2/B3 vì `25−25=0`. Nếu hợp đồng cần đủ posting, count và tập khóa phải xác nhận đủ ba dòng; sum 40 đơn độc không đủ.

**Bài 2.** Kết luận 80 sai vì trừ kết quả thuộc hai trạng thái khác nhau. Bảng sửa:

| Bản | U-A/1000 | U-B/2000 | U-AB | Tập toàn phạm vi |
|---|---:|---:|---:|---|
| T0 | 125 | 85 | 210 | R1–R8, 8 khóa |
| T1 | 120 | 85 | 205 | Thêm R9 −5, 9 khóa |

Muốn chấp nhận T1 cần bằng chứng nguồn về R9 gồm khóa, dấu, posting date và thời điểm/bản nó được đưa vào; đồng thời cần hồ sơ các run mới với cùng S1/T1, danh tính và quyền không đổi. Giữ biên bản T0, không sửa 125 cũ thành 120 mà mất lịch sử công bố.

**Bài 3.** Đánh giá phải tách theo đầu ra:

| Đầu ra | Kết luận | Lý do |
|---|---|---|
| Chi tiết U-A | PASS cho đúng ca/đường này nếu đã xác minh run | Ba khóa R1–R3 và 125 đúng phạm vi 1000 |
| KPI U-A | FAIL | Total 210 chứa phần ngoài phạm vi đọc đã duyệt |
| Export U-A | FAIL | Trả R4–R8 là tiết lộ dữ liệu 2000, dù màn hình chi tiết hẹp |
| Thông báo U-0 | FAIL | Không mở chi tiết nhưng lộ tổng được bảo vệ 210 |

Hồ sơ tổng thể chưa đạt. Lưu cấu hình đường KPI/export, danh tính, quyền hữu hiệu và run; đề nghị nhóm có nhiệm vụ kiểm provider/role/đường xử lý liên quan. Không tự cấp quyền 2000 cho U-A hoặc ghi “do người dùng chưa có đủ quyền” để hợp thức hóa lộ dữ liệu.

**Bài 4.** Theo ma trận ban đầu, tỷ lệ U-A=`125/100=125%`; U-B=`85/100=85%`; U-AB=`210/200=105%`. Không cộng hoặc trừ các tỷ lệ giữa người dùng.

Một biên bản tối thiểu có thể ghi:

| Mục | Nội dung bàn giao của Bài 4 |
|---|---|
| Quyết định công bố | Chưa nghiệm thu thay đổi; giữ nguyên biên bản đã duyệt, không công bố U-A=210 là phạm vi hợp lệ mới |
| Điểm sai quyền | U-A nhận dòng công ty 2000 qua báo cáo và export dù ma trận chỉ cho phép 1000; số 210 đúng toàn doanh nghiệp không làm hành vi này đúng quyền |
| Bằng chứng 1 | Yêu cầu hỗ trợ, bản phê duyệt phạm vi và phiên bản/toàn bộ role hữu hiệu trước–sau, do người có nhiệm vụ đối chiếu |
| Bằng chứng 2 | Hồ sơ run cùng S1/T0: danh tính, bộ lọc hữu hiệu, KPI/chi tiết/export, mã bằng chứng và các khóa R4–R8 ngoài phạm vi U-A |
| Xử lý | Nhóm có thẩm quyền xác minh nguyên nhân và thay đổi quyền theo quy trình; không tự cấp thêm quyền hoặc dùng admin để hợp thức hóa kết quả |
| Hồi quy 1 | U-A chỉ nhận R1–R3, doanh thu 125, plan 100, tỷ lệ 125% theo đúng đường được phép |
| Hồi quy 2 | U-A không nhận dòng hoặc số tổng của công ty 2000/toàn phạm vi qua KPI, drill, điều hướng và export thuộc phạm vi thử; không lộ 85/210 |
| Hồi quy 3 | U-AB vẫn nhận đủ R1–R8, subtotal 125/85, tổng 210, plan 200 và tỷ lệ 105%; quyền hợp lệ không bị mất |

Các dòng hồi quy là **kết quả kỳ vọng cần chạy lại**, không phải PASS đã quan sát. Mỗi ca phải có trạng thái thực thi, bằng chứng và người xác nhận trước khi đóng vấn đề.

</details>

<details>
<summary>Đối chiếu câu hỏi tự kiểm tra</summary>

**Câu 1.** Có thể mỗi người được phép đọc một công ty khác nhau. Cần cùng app/query, selection, bản dữ liệu và tham chiếu theo người dùng trước khi đánh giá; yêu cầu bằng số giữa hai phạm vi khác nhau thường sai.

**Câu 2.** Chỉ dùng khi measure cộng được, tập A/B không chồng nhau, U-AB đúng là hợp hai tập và mọi ngữ cảnh về dữ liệu/tiền tệ/bộ lọc giống nhau. Tỷ lệ phải tính lại từ tổng tử số và tổng mẫu số, không cộng các phần trăm.

**Câu 3.** Chưa. Value help và quyền đọc là hai phép kiểm khác nhau. Cần thử dữ liệu trả về bằng các thao tác được phê duyệt, bao gồm tổng, chi tiết và các đầu ra liên quan; không xem việc ẩn mã lựa chọn là bằng chứng toàn diện.

**Câu 4.** U-0 thiếu phạm vi đọc nên không có cơ sở đo doanh thu của tập được bảo vệ. No-access/no-authorized-data là trạng thái quyền hoặc kết quả trong phạm vi được phép, khác một phép tính hoàn tất chứng minh số ròng 0 của nghiệp vụ.

**Câu 5.** Quyền hữu hiệu có thể nhận thêm từ các role được gán, không chỉ role cũ. Nếu tài khoản đọc rộng hơn ma trận, cần xác minh thay đổi và toàn bộ quyền hữu hiệu, rồi hồi quy; tên role nghe ít rủi ro không chứng minh phạm vi dữ liệu hẹp.

</details>

## 12. Checklist nghiệm thu so sánh theo người dùng

- [ ] Đã ghi đúng hệ thống, client nếu có, edition/release và định danh app/query/đường tiêu thụ.
- [ ] Hợp đồng chỉ tiêu xác định grain, công thức, dấu, loại tiền, đơn vị và cách tổng hợp.
- [ ] Bộ lọc hữu hiệu giữ cùng kỳ/ngày, ledger, tài khoản và trạng thái item trong các run so sánh.
- [ ] Bản dữ liệu tham chiếu được chứng minh; thay đổi giữa các run có delta và cách xử lý rõ ràng.
- [ ] Ma trận người dùng nêu riêng quyền chức năng, phạm vi đọc và quyền chi tiết/nguồn/hành động khác.
- [ ] Nhóm có nhiệm vụ đã kiểm danh tính và quyền hữu hiệu, bao gồm các role bổ sung.
- [ ] Tham chiếu theo từng tài khoản có subtotal, số dòng và tập khóa đúng grain, không chỉ grand total.
- [ ] Các cặp posting net-zero và trường hợp thiếu dữ liệu được kiểm mà không bị sum che mất.
- [ ] Ca âm tính xác nhận không lộ dữ liệu hoặc tổng ngoài quyền qua các đầu ra thuộc phạm vi thử.
- [ ] Không biến lỗi thực thi, từ chối hoặc không có dữ liệu được phép thành kết quả nghiệp vụ 0.
- [ ] Bảng kỳ vọng, quan sát thực tế và quyết định được tách rõ; không ghi PASS cho ca chưa chạy.
- [ ] Bằng chứng được chia sẻ đúng người nhận; có chủ chỉ tiêu, chủ dữ liệu và người phụ trách phân quyền xác nhận phần mình.

## 13. Tài liệu tham khảo

Các nguồn dưới đây dùng để kiểm tra khả năng và cơ chế của SAP. Chọn đúng edition, release, app và provider khi triển khai; case giả định của bài không chứng minh một tenant đã được cấu hình hoặc nghiệm thu.

1. [SAP Help — Authorization Model](https://help.sap.com/docs/SAP_S4HANA_CLOUD/53e36b5493804bcdb3f6f14de8b487dd/b9fd81647cdf45f5ad462a50222c2caa.html): tra cấu trúc IAM/business role/restriction trong Public Edition và ảnh hưởng của quyền tổng hợp từ nhiều role.
2. [SAP Learning — Maintaining Business Role Restrictions](https://learning.sap.com/courses/managing-user-identity-and-access-in-sap-s-4hana-cloud-public-edition/maintaining-business-role-restrictions_e9b93fbd-3a0e-4263-af70-8d4fded52f1a): phân biệt quyền chức năng, Read/Write/Value Help và restriction field, không dùng value help thay bằng chứng quyền đọc.
3. [SAP Learning — Creating an Authorization Trace](https://learning.sap.com/courses/managing-user-identity-and-access-in-sap-s-4hana-cloud-public-edition/creating-an-authorization-trace_c872d7fa-4a8e-4635-ba4f-df2f86f5f0d7): tra cách thu và phân tích kiểm tra quyền của business user trong Public Edition theo phạm vi hỗ trợ.
4. [SAP Help — CDS Access Controls](https://help.sap.com/docs/SUPPORT_CONTENT/bwplaolap/3361386606.html): xem phân tích quyền của query/CDS và các điều kiện phụ thuộc công nghệ; không thay thế tài liệu riêng của app/release.
5. [SAP Help — Display Line Items in General Ledger](https://help.sap.com/docs/r/0fa84c9d9c634132b7c4abb9ffdd8f06/latest/en-US/bd874158706b9144e10000000a4450e5.html): tra ngữ nghĩa và phạm vi báo cáo dòng sổ cái khi chọn đường chi tiết để đối chiếu.
6. [SAP Support — KBA 2513783, Restrict User Authorization by Company Code](https://userapps.support.sap.com/sap/support/knowledge/en/2513783): điểm tra cứu chính thức về giới hạn company code trong Maintain Business Roles của Public Edition; phần nội dung đầy đủ có thể yêu cầu quyền truy cập SAP Support, không coi trang giới thiệu là hướng dẫn cấu hình hoàn chỉnh.
