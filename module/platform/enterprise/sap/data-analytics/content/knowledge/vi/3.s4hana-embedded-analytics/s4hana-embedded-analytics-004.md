# Chạy báo cáo với biến bắt buộc và khoảng thời gian

> Một báo cáo chỉ có ý nghĩa khi biết chính xác biến nào đã được gửi vào truy vấn, trường ngày nào bị giới hạn và ai đang được phép xem dữ liệu. Điền đủ ô có dấu bắt buộc giúp truy vấn chạy được; kiểm chứng phạm vi đã thực thi và đối chiếu chứng từ mới cho biết kết quả có đúng yêu cầu hay không.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Lập danh sách đầu vào của một báo cáo S/4HANA, phân biệt biến bắt buộc, mặc định, giá trị suy dẫn và bộ lọc bổ sung.
- Chuyển một yêu cầu như “doanh thu tháng trước” thành hợp đồng trường ngày, khoảng đóng/mở, lịch tài chính, phạm vi tổ chức và đồng tiền rõ ràng.
- Thực hiện một lượt chạy có thể tái lập: xác nhận đúng ứng dụng/query, kiểm tra bộ lọc hữu hiệu, chạy và lưu dấu mốc cùng bằng chứng.
- Đối chiếu kết quả theo công ty và chứng từ tại hai đầu khoảng thời gian, không chỉ nhìn một số tổng.
- Phân biệt đầu vào không hợp lệ, truy vấn thất bại, kết quả cũ và kết quả không có dữ liệu; xử lý mà không tự mở rộng quyền hoặc thay định nghĩa chỉ tiêu.

## 1. Đủ biến đầu vào chưa có nghĩa là đúng câu hỏi

Người dùng yêu cầu “xem doanh thu tháng 11”. Trong một báo cáo, trường thời gian là ngày hạch toán; trong báo cáo khác là ngày hóa đơn hoặc ngày chứng từ. Cả hai đều nhận khoảng từ 01/11 đến 30/11 nhưng có thể trả số khác nhau mà không có lỗi tính toán.

Tương tự, lựa chọn năm tài chính không tự nói rằng đang lấy cả năm, lũy kế đến kỳ đang chọn hay riêng một kỳ. Một trường gọi là ngày tham chiếu có thể phục vụ định giá, cơ cấu hoặc trạng thái tại ngày, không nhất thiết giới hạn ngày phát sinh.

Vì vậy, trước khi bấm chạy cần trả lời ba câu hỏi:

1. **Đây là báo cáo nào?** Ghi ứng dụng, query/nguồn và edition/release thực tế. Tên giao diện giống nhau không bảo đảm cùng định nghĩa.
2. **Đầu vào có nghĩa gì?** Một giá trị được dùng để lọc dòng, tính toán, quy đổi, chọn cơ cấu hay xác định ngữ cảnh khác?
3. **Kết quả cần chứng minh điều gì?** Tổng phát sinh trong kỳ, số dư tại ngày hay so sánh nhiều kỳ? Các loại đó không nghiệm thu thay cho nhau.

Sản phẩm của bài là **hồ sơ một lượt chạy** gồm hợp đồng đầu vào, các giá trị đã phân giải, trạng thái thực thi, kết quả đối chiếu và ngoại lệ. Đây không phải hướng dẫn thay đổi định nghĩa query hoặc cấu hình phân quyền.

## 2. Lập danh mục biến và bộ lọc của đúng báo cáo

### 2.1. Phân loại theo vai trò, không chỉ theo vị trí trên màn hình

| Loại đầu vào | Vai trò cần kiểm tra | Điều không được tự suy ra |
|---|---|---|
| Biến/parameter bắt buộc | Có giá trị hợp lệ trước khi thực thi theo contract của query/app | Mọi báo cáo đều bắt buộc cùng bộ công ty, sổ, năm, ngày |
| Biến tùy chọn | Có thể giới hạn thêm hoặc để không chọn theo quy tắc đã xác minh | Để trống luôn có nghĩa là “tất cả”, hoặc luôn có nghĩa là “không có” |
| Giá trị mặc định | Được điền sẵn khi mở ứng dụng hoặc nạp view/variant | Là giá trị người dùng hiện muốn, hay đã được duyệt cho lần chạy này |
| Giá trị suy dẫn | Hệ thống tính từ đầu vào khác, người dùng, ngày hệ thống hoặc cấu hình | Giống nhau ở mọi công ty, lịch tài chính và ngày chạy |
| Bộ lọc ở query/mô hình | Ràng buộc dữ liệu đã có trong định nghĩa | Bỏ bộ lọc trên giao diện sẽ bỏ được ràng buộc nền |
| Bộ lọc tương tác | Chọn từ bảng, biểu đồ, trang hoặc điều hướng | Chỉ là hiệu ứng hình ảnh và không tác động tới số liệu |
| Quyền dữ liệu | Giới hạn phạm vi người dùng được đọc | Là bộ lọc có thể xóa hoặc mở rộng bằng variant |

Trong tài liệu SAP về CDS analytical queries, filter variable và parameter được mô tả theo các cơ chế khác nhau; khả năng giá trị đơn, nhiều giá trị và biểu thức lựa chọn phụ thuộc mô hình lẫn release. Bài này không áp đặt một annotation hoặc một kiểu prompt cho mọi query. Khi cần biết một ô nhận khoảng, danh sách hay một mã đơn, phải kiểm tra metadata/tài liệu của đúng đối tượng. [Tài liệu SAP về annotations của analytical queries](https://help.sap.com/docs/SUPPORT_CONTENT/bwplaolap/3361385699.html)

### 2.2. Mẫu kiểm kê đầu vào trước khi chạy

| Trường hiển thị | Định nghĩa nghiệp vụ | Kiểu lựa chọn đã xác minh | Bắt buộc? | Nguồn giá trị | Bằng chứng cần giữ |
|---|---|---|---|---|---|
| Company Code | Công ty pháp lý của dòng nguồn | Một/nhiều mã theo query | Theo query | Người dùng hoặc context | Mã thực tế, không chỉ tên |
| Ledger | Sổ của số liệu đang đọc | Theo query; có báo cáo chỉ cho một mã | Theo query | Mặc định hoặc nhập | Giá trị đã thực thi |
| Posting Date | Ngày hạch toán của dòng | Khoảng nếu báo cáo hỗ trợ | Theo query | Nhập hoặc ngày tương đối | Từ ngày, đến ngày, phép so sánh |
| Fiscal Year/Period | Năm/kỳ theo lịch tài chính | Một kỳ hoặc khoảng theo query | Theo query | Nhập/suy dẫn | Năm, kỳ, variant liên quan |
| Key/Reference Date | Ngày tham chiếu cho quy tắc cụ thể | Thường là một ngày, cần xác minh | Theo query | Nhập/suy dẫn | Vai trò của ngày, không chỉ giá trị |
| Currency/Unit | Loại tiền, tiền hiển thị hoặc đơn vị | Theo thiết kế chỉ tiêu | Theo query | Mặc định/nhập | Loại tiền và quy tắc chuyển đổi |

Bảng trên là **mẫu kiểm kê**, không phải danh sách trường chắc chắn có trên mọi ứng dụng. Ví dụ, SAP có query *G/L Account Flow by Date Function* mà fiscal year variant là bắt buộc nhưng company code không bắt buộc. Đây là minh chứng rằng phải đọc hợp đồng từng query, không lấy thói quen ở báo cáo khác để điền thay. [SAP: G/L Account Flow by Date Function](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0fa84c9d9c634132b7c4abb9ffdd8f06/fcf95f6d1a424028a37593d45f94f625.html)

### 2.3. Bắt buộc, mặc định và quyền là ba việc riêng

Một ô bắt buộc được điền sẵn vẫn cần kiểm tra. Ví dụ, ledger mặc định hợp lệ về kỹ thuật nhưng không phải sổ đã chốt với kế toán. Việc không có lỗi validation chỉ chứng minh đầu vào qua kiểm tra hệ thống, không chứng minh chọn đúng báo cáo.

Ngược lại, một công ty có trong danh mục lựa chọn không bảo đảm người dùng có quyền đọc số liệu tương ứng. Kết quả value help, kết quả tổng hợp và quyền truy nguồn có thể được kiểm soát theo các cơ chế khác nhau của ứng dụng. Nghiệm thu bằng tài khoản đại diện đã được phê duyệt, không dùng admin rồi suy ra quyền của mọi người.

Không điền một giá trị giả vào biến bắt buộc chỉ để vượt prompt; không chọn khoảng cực rộng để “chắc có dữ liệu”. Nếu yêu cầu chưa xác định được ngày, ledger hoặc loại tiền cần thiết, ghi nhận thiếu đầu vào và làm rõ trước khi công bố số.

## 3. Chuẩn hóa khoảng thời gian trước khi thực thi

### 3.1. Ghi đủ trường ngày và biên khoảng

Hợp đồng “tháng 11/2026 theo ngày hạch toán” cần tối thiểu:

- Trường được giới hạn: ngày hạch toán, không phải ngày chứng từ.
- Giá trị: từ `2026-11-01` đến `2026-11-30`.
- Quy tắc biên: bao gồm cả hai ngày, nếu đúng hành vi đã kiểm chứng của ô khoảng ngày.
- Phạm vi nguồn, công ty, ledger, trạng thái và loại tiền đi kèm.
- Ngày/giờ chạy, trạng thái làm mới và mốc nguồn đủ dữ liệu để diễn giải kết quả.

Dùng ISO `YYYY-MM-DD` trong hồ sơ để tránh nhập `11/12` bị hiểu thành 11 tháng 12 hoặc 12 tháng 11. Trên giao diện nhập theo định dạng mà hệ thống yêu cầu, rồi kiểm tra lại giá trị đã parse bằng calendar/value help hoặc phần tóm tắt điều kiện. Không đổi locale hay cấu hình người dùng khi nhiệm vụ chỉ là chạy báo cáo.

### 3.2. Date khác timestamp

**Trường Date** biểu diễn ngày nghiệp vụ; không tự cộng/trừ múi giờ vào một Posting Date thuần ngày. **Trường timestamp** biểu diễn thời điểm; việc chọn “ngày” hoặc “tháng” cần xác định múi giờ quy chiếu và cách hệ thống tạo khoảng.

Ví dụ học tập độc lập: để chọn các sự kiện thuộc tháng 11/2026 theo giờ Việt Nam `UTC+07:00`, hợp đồng timestamp có thể là từ `2026-11-01T00:00:00+07:00` bao gồm, đến `2026-12-01T00:00:00+07:00` không bao gồm. Hai biên tương ứng UTC là `2026-10-31T17:00:00Z` và `2026-11-30T17:00:00Z`.

Quy tắc nửa mở trên là lựa chọn minh họa của hợp đồng sự kiện, **không phải khẳng định mọi bộ lọc ngày SAP chuyển đổi như vậy**. Với app thực tế, xác minh kiểu trường, semantics của operator và biên được gửi. Tránh giả định “đến 23:59:59” bao phủ mọi độ chính xác timestamp; dùng đúng công cụ mà app hỗ trợ.

### 3.3. Ngày tương đối cần lưu cả biểu thức và ngày đã phân giải

Các biểu thức như *Today*, *Last Week* hoặc một date function chỉ dùng được khi app/query hỗ trợ và cấu hình tương ứng đã được bật. Trong một số ứng dụng dựa trên SAPUI5, semantic date operators có thể dùng ở filter bar; điều đó không bảo đảm mọi app của tenant đều có cùng menu ngày. [SAP: Enabling Semantic Operators in the Filter Bar](https://help.sap.com/docs/SAPUI5/538009aec85e4e99b31f4d2de2443abe/fef65d03d01a4b2baca28983a5449cf7.html?locale=en-US&state=PRODUCTION&version=1.108)

Hồ sơ nên ghi hai lớp:

| Nội dung | Ví dụ hồ sơ |
|---|---|
| Biểu thức đã chọn | Tháng lịch trước, theo chức năng đã xác minh của app |
| Thời điểm phân giải | 03/12/2026; ngữ cảnh ngày tham chiếu của chức năng đã xác minh |
| Khoảng cụ thể đã thực thi | `2026-11-01` đến `2026-11-30`, bao gồm hai biên |
| Trường dữ liệu | Posting Date |
| Mục đích | Báo cáo vận hành, không phải ảnh chốt bất biến |

Cùng một variant chứa biểu thức tương đối có thể chọn khoảng khác khi mở vào tháng sau. Variant lưu điều kiện không nhất thiết lưu ảnh dữ liệu. Một khoảng cố định cũng không đóng băng dữ liệu nguồn: chứng từ hạch toán bổ sung vào ngày cũ vẫn có thể làm số thay đổi ở lần chạy mới.

### 3.4. Lịch tài chính không được suy từ tháng lịch

Nếu query nhận fiscal year/period, dùng đúng lịch tài chính và quy tắc quy đổi. Ngày trong tháng 4 có thể thuộc kỳ 1 của một lịch giả định bắt đầu từ tháng 4, nhưng cần xác minh năm tài chính được gán và có quy tắc lệch năm hay không. Không tự lấy `MONTH(date)` làm fiscal period.

SAP công bố các derivation function dùng date function cùng fiscal year variant để ra ngày cụ thể; cũng có function chuyển khoảng Posting Date thành khoảng fiscal year period. Hãy kiểm tra đối tượng và phiên bản có áp dụng trên hệ thống trước khi dựa vào kết quả suy dẫn. Tài liệu này không nói rằng mọi query đều đã sử dụng các function đó. Tra riêng [Posting Date Range to Fiscal Year per Interval](https://help.sap.com/docs/SAP_S4HANA_CLOUD/c0c54048d35849128be8e872df5bea6d/104f5fe16d7b43fda432ba44d42eb142.html) cho cơ chế chuyển khoảng ngày. [SAP: Fiscal Single Date Functions](https://help.sap.com/docs/SAP_S4HANA_CLOUD/c0c54048d35849128be8e872df5bea6d/89f8ccff992442b6b9793963eafcb503.html)

Kỳ đặc biệt hoặc số dư mở đầu cần tiêu chí riêng nếu báo cáo có hỗ trợ. Chọn kỳ 12 không tự bao gồm mọi bút toán điều chỉnh năm; lựa chọn “năm” cũng phải làm rõ có cộng số dư đầu kỳ vào phát sinh hay không. Nếu báo cáo nhận cả ngày và kỳ, xác định cách kết hợp hai điều kiện; không tưởng một ô tự ghi đè ô kia.

## 4. Thực hiện một lượt chạy có thể tái lập

### 4.1. Chuẩn bị và xác nhận các điều kiện hữu hiệu

1. Mở đúng ứng dụng/query đã được duyệt, đúng hệ thống và edition/release. Kiểm tra tên kỹ thuật nếu app cho hiển thị, hoặc dùng hồ sơ định danh của nhóm quản trị.
2. Chọn tài khoản đã được cấp đúng phạm vi. Ghi người dùng/nhóm quyền trong biên bản nội bộ được phép lưu, không đưa dữ liệu cá nhân vào ví dụ công khai.
3. Chọn view/variant mong muốn nếu có. Kiểm tra mọi giá trị đã được nạp, kể cả mặc định và điều kiện từ điều hướng.
4. Mở phần điều chỉnh bộ lọc hoặc prompt mà app hỗ trợ. Kiểm tra các trường chưa hiển thị có điều kiện đang tác động hay không.
5. Điền biến bắt buộc bằng mã hợp lệ. Xác nhận loại lựa chọn: giá trị đơn, danh sách, khoảng, bao gồm hoặc loại trừ.
6. Kiểm tra trường thời gian, biên, lịch, loại tiền và các điều kiện giao nhau. Chưa đủ nghĩa thì chưa chạy để công bố.

Trong các app *multidimensional data grid* được tài liệu SAP mô tả, filter bar giới hạn query; có *Adapt Filters* để hiện/ẩn trường và có thể lưu thiết lập thành view/variant. Tài liệu cũng lưu ý không nên bỏ trường đã có default khỏi filter bar. Tên nút, vị trí và khả năng trên một app khác phải kiểm tra riêng. [SAP: Filter Bar](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a630d57fc5004c6383e7a81efee7a8bb/bb3d42e09a664be49d88d485a12fa170.html)

**Ẩn trường không phải bằng chứng bỏ điều kiện.** Một dashboard nhìn thoáng không đồng nghĩa phạm vi rộng hơn. Cần xem các điều kiện hữu hiệu đã áp dụng, hoặc kiểm tra bằng mẫu có khả năng phân biệt hai giả thuyết.

### 4.2. Chạy và kiểm tra trạng thái, không chụp màn hình quá sớm

Tùy app, thao tác thực thi có thể là *Go*, *Execute*, áp dụng prompt hoặc tự chạy sau thay đổi. Dùng hướng dẫn của ứng dụng thay vì bắt mọi app có cùng nút. Sau khi thực thi:

- Đợi trạng thái tải hoàn tất hoặc nhận thông báo thất bại rõ ràng.
- Kiểm tra kết quả có thuộc bộ biến mới không. Ghi trạng thái làm mới, không chỉ thời gian chụp ảnh.
- Kiểm tra mã công ty, đơn vị, tiền và các tiêu đề kỳ trên kết quả.
- Đối chiếu một vài khóa nằm trong/ngoài phạm vi, gồm hai biên khoảng ngày.
- Kiểm tra số dòng hoặc số khóa trong khả năng app cung cấp; một bảng tổng hợp có ít hàng không chứng minh nguồn chỉ có bấy nhiêu dòng.
- Lưu bằng chứng phù hợp: bộ biến, tóm tắt kết quả, mẫu nguồn được phép, thời điểm và người xác nhận.

Không tự đổi query, mở quyền, sửa nguồn hoặc chạy một truy vấn khác thay thế mà vẫn ghi là kết quả của lượt ban đầu. Nếu cần thay đổi phạm vi, tạo một lượt có danh tính và lý do riêng.

### 4.3. Phân biệt bốn trạng thái thường bị trộn

| Trạng thái | Có thể kết luận gì? | Hành động đúng |
|---|---|---|
| Đầu vào thiếu/không hợp lệ | Chưa có lượt thực thi hợp lệ theo bộ biến cần chạy | Sửa đúng đầu vào; không dùng số cũ làm kết quả mới |
| Lượt chạy lỗi hoặc hết thời gian chờ | Chưa xác minh được kết quả của lượt đó | Ghi lỗi và trạng thái; kiểm tra cơ chế retry được phép |
| Kết quả đang hiển thị từ lần trước | Chỉ phản ánh lần cũ nếu nhận diện được | Không ghi đã áp dụng bộ lọc mới; chạy lại và xác minh |
| Lượt chạy thành công, không có dữ liệu | Chưa chắc số nghiệp vụ bằng 0 | Kiểm tra bộ lọc, quyền, trạng thái nguồn và mẫu đối chiếu cùng phạm vi |

Một app có thể giữ kết quả cũ trong khi yêu cầu mới lỗi hoặc đang tải. Đây là tình huống cần thử, không phải hành vi đảm bảo giống nhau ở mọi app. Khi xuất file, trước hết phải nhận diện kết quả nào được xuất và giới hạn xuất của app; không mặc định file chứa mọi chi tiết nguồn.

### 4.4. Luồng chạy và nghiệm thu

```mermaid
flowchart TD
    A["Xác nhận ứng dụng và câu hỏi nghiệp vụ"] --> B["Đọc contract biến và quyền"]
    B --> C["Nạp variant rồi kiểm tra điều kiện hữu hiệu"]
    C --> D["Phân giải trường ngày và khoảng cụ thể"]
    D --> E{"Đủ đầu vào hợp lệ?"}
    E -->|Không| F["Ghi thiếu sót và làm rõ, không công bố"]
    E -->|Có| G["Thực thi và nhận diện lượt chạy"]
    G --> H{"Kết quả mới thành công?"}
    H -->|Không| I["Giữ bằng chứng lỗi, phân biệt số cũ"]
    H -->|Có| J["Đối chiếu biên ngày, công ty và chứng từ"]
    J --> K{"Phạm vi và số liệu đạt?"}
    K -->|Không| L["Khoanh vùng chênh lệch, không sửa tay số"]
    K -->|Có| M["Lưu hồ sơ lượt chạy và kết luận có phạm vi"]
```

## 5. Sản phẩm mẫu: chạy doanh thu tháng 11 theo Posting Date

### 5.1. Contract giả định của tình huống

Tên `Q_REV_DATE` bên dưới chỉ là mã học tập, **không phải App ID hay technical query SAP có sẵn**. Giả định nhóm dự án đã xác minh báo cáo này trên hệ thống thử nghiệm và ký hợp đồng:

- Đầu ra là doanh thu đã ghi sổ theo Posting Date, không phải tiền thu hay doanh thu theo Billing Date.
- Bốn nhóm đầu vào bắt buộc của **riêng báo cáo giả định này**: công ty, ledger, khoảng Posting Date và mã tiền.
- Cho phép chọn hai công ty 1000 và 2000; ledger `0L`; tiền VND; khoảng ngày bao gồm hai biên.
- Số tiền trong fixture đã là **đóng góp có dấu vào doanh thu**, đơn vị triệu VND nếu Currency=VND. Không cần đảo dấu lần nữa.
- Chỉ dòng đã posted, thuộc ledger và đồng tiền chọn mới được lấy. Không tính parked vào actual.
- Mỗi mã dòng biểu diễn một khóa nguồn đầy đủ đã được ánh xạ trong hồ sơ. Nhãn ngắn trong bảng chỉ dùng để đọc bài, không là thiết kế khóa sản xuất.
- Người `U-AB` được xem 1000 và 2000; `U-A` chỉ 1000; `U-0` không có dữ liệu được phép trong tập này. Hành vi UI khi bị từ chối theo app, nhưng không được lộ số liệu ngoài quyền.

Fixture được đọc tại ngày 03/12/2026, sau khi A6 đã ghi sổ. Mọi dòng đều thuộc nguồn giả định duy nhất của bài.

| Dòng | Công ty | Ledger | Posting Date | Document Date | Trạng thái | Currency | Đóng góp doanh thu | Đủ điều kiện tháng 11? |
|---|---|---|---|---|---|---|---:|---|
| A1 | 1000 | 0L | 2026-10-31 | 2026-10-30 | Posted | VND | +40 | Không: trước khoảng |
| A2 | 1000 | 0L | 2026-11-01 | 2026-10-31 | Posted | VND | +100 | Có: đúng biên đầu |
| A3 | 1000 | 0L | 2026-11-15 | 2026-11-15 | Posted | VND | +50 | Có |
| A4 | 1000 | 0L | 2026-11-30 | 2026-12-01 | Posted | VND | −20 | Có: đúng biên cuối |
| A5 | 1000 | 0L | 2026-12-01 | 2026-11-30 | Posted | VND | −30 | Không: sau khoảng |
| A6 | 1000 | 0L | 2026-11-30 | 2026-11-30 | Posted | VND | +10 | Có; nhập/posted ngày 02/12 |
| B1 | 2000 | 0L | 2026-11-10 | 2026-11-10 | Posted | VND | +80 | Có |
| B2 | 2000 | 0L | 2026-11-30 | 2026-11-30 | Posted | VND | −10 | Có |
| P1 | 1000 | 0L | 2026-11-20 | 2026-11-20 | Parked | VND | +25 | Không: chưa posted |
| L1 | 1000 | 2L | 2026-11-20 | 2026-11-20 | Posted | VND | +60 | Không: khác ledger |
| C1 | 1000 | 0L | 2026-11-22 | 2026-11-22 | Posted | USD | +2 | Không: khác Currency |

Dòng C1 có đơn vị riêng là triệu USD, không cộng +2 vào triệu VND. Tình huống không cung cấp tỷ giá và không yêu cầu quy đổi. L1 chỉ là dòng khác ledger để thử bộ lọc; không suy diễn quan hệ giữa các ledger từ mẫu này.

### 5.2. Bộ biến được duyệt và kết quả kỳ vọng

| Mục hồ sơ | Giá trị cho lượt R2 |
|---|---|
| Báo cáo | Q_REV_DATE, định danh học tập đã ánh xạ trong môi trường thử |
| Công ty yêu cầu | 1000, 2000 |
| Ledger | 0L |
| Trường thời gian | Posting Date |
| Khoảng | 2026-11-01 đến 2026-11-30, bao gồm hai ngày |
| Currency | VND; đơn vị hiển thị triệu VND |
| Trạng thái được chọn | Posted theo contract của report |
| Thời điểm quan sát | 03/12/2026, sau khi A6 đã sẵn sàng |
| Người chạy | U-AB; phạm vi quyền gồm hai công ty |
| Điều kiện tương tác khác | Không có lọc một công ty hoặc drill/context khác ngoài hồ sơ |

Tính độc lập theo dòng đủ điều kiện:

```text
1000 = A2 + A3 + A4 + A6 = 100 + 50 - 20 + 10 = 140 triệu VND
2000 = B1 + B2 = 80 - 10 = 70 triệu VND
Tổng = 140 + 70 = 210 triệu VND
Số dòng nguồn đủ điều kiện = 6; số khóa nguồn duy nhất = 6
```

Bảng tổng hợp hai hàng công ty không có nghĩa nguồn chỉ có hai dòng. Khi người dùng drill, số dòng hiện ra còn phụ thuộc grain và quyền ứng dụng. Đối chiếu sáu khóa ở lớp/ứng dụng có quyền thích hợp, không đòi app tổng hợp phải cho xuất mọi dòng kỹ thuật.

### 5.3. Các kiểm tra phân biệt lỗi chọn biến

| Ca kiểm tra độc lập | Kết quả có thể tính từ fixture | Ý nghĩa |
|---|---|---|
| Đúng contract R2, U-AB | 1000=140; 2000=70; tổng 210 | Đủ cả hai biên và các dòng được phép |
| Cùng R2, U-A | 1000=140; không có số của 2000 | Lọc 1000 không thay cho kiểm thử quyền |
| Cùng R2, U-0 | Không lộ sáu dòng hay tổng 210/140/70 | Không dùng admin làm bằng chứng quyền âm tính |
| Bỏ sai ngày cuối, lấy đến 29/11 | 1000=150; 2000=80; tổng 230 | Thiếu A4/A6/B2 làm tổng tăng, không phải luôn giảm |
| Đổi **riêng trường ngày** sang Document Date, giữ điều kiện khác | 1000=50−30+10=30; 2000=70; tổng 100 | Đúng khoảng chữ nhưng khác câu hỏi |
| Chọn thêm ledger 2L, nếu query cho phép trong một ca riêng | Tổng theo fixture thêm 60 thành 270 | Không coi là kết quả R2 và không cộng ledger ngoài contract |
| Gồm cả P1 sai trạng thái | Tổng 235 | Đủ biến UI vẫn sai tập nghiệp vụ |

Các ca trong bảng **độc lập**, không cộng dồn lỗi. C1 luôn bị loại trong các ca còn giữ Currency=VND. Không dùng số 235 rồi cộng tiếp 60 để giải thích một lượt mà chưa xác minh cả hai thay đổi.

### 5.4. Ngoại lệ: cùng khoảng cố định nhưng số đổi sau ngày chốt

Tại lượt R1 vào 01/12, A6 chưa được posted. Với cùng công ty, ledger và Posting Date tháng 11:

```text
R1: 1000 = 100 + 50 - 20 = 130; 2000 = 70; tổng = 200
R2: 1000 = 140; 2000 = 70; tổng = 210
Chênh lệch R2 - R1: 1000 +10; 2000 0; toàn phạm vi +10
```

Không sửa variant thành tháng 12 để làm mất A6 khỏi tháng 11. Cần giữ R1 như bản công bố theo bằng chứng lúc chốt, xác nhận A6 có Posting Date tháng 11 nhưng được posted ngày 02/12, rồi quyết định xuất R2 điều chỉnh hoặc giải thích biến động theo quy trình nghiệp vụ.

Nếu R2 chỉ là live report hiện hành, ghi rõ không phải ảnh đóng băng của ngày 01/12. Nếu tổ chức cần tái hiện “đúng dữ liệu đã biết lúc chốt”, khả năng đó phải được thiết kế và lưu bằng chứng riêng; nhập một ngày tham chiếu bất kỳ không tự tạo lịch sử hệ thống.

### 5.5. Ba quyết định thiết kế và hồ sơ bàn giao

1. **Chọn Posting Date trước, không chỉ chọn nhãn tháng.** Mẫu A2/A4/A5 làm khác biệt với Document Date nhìn thấy được. Nếu test chỉ dùng chứng từ có hai ngày trùng nhau, hai cách chọn sai/đúng vẫn có thể cho cùng số.
2. **Giữ ledger, trạng thái, Currency và quyền trong cùng hợp đồng.** L1/P1/C1 có chủ đích để phát hiện các chiều bị bỏ quên. Kiểm tra thời gian riêng lẻ không chứng minh toàn bộ report đúng.
3. **Giữ danh tính lần chạy thay vì ghi đè số cũ.** R1=200 và R2=210 cùng đúng trong hai mốc nguồn khác nhau. Hồ sơ cần giải thích +10, không tự kết luận query ngẫu nhiên thay đổi.

Hồ sơ đầu ra hoàn chỉnh của tình huống:

```yaml
run_id: R2-DEMO-20261203
report: Q_REV_DATE
purpose: Doanh thu đã posted tháng 11 theo ngày hạch toán
requested_scope:
  company_codes: ["1000", "2000"]
  ledger: "0L"
  currency: VND
  unit: million
  date_field: PostingDate
  from_date: "2026-11-01"
  to_date: "2026-11-30"
  boundaries: inclusive_dates
  included_status: Posted
execution:
  actor: U-AB
  observed_on: "2026-12-03"
  source_cutoff_note: A6 đã được posted ngày 02/12
  refresh_status: Mẫu kết quả kỳ vọng; chưa chạy tenant thực tế
expected:
  company_1000: 140
  company_2000: 70
  total: 210
  unique_source_rows: 6
comparison:
  prior_run: R1-DEMO-20261201
  prior_total: 200
  delta_total: 10
  explanation: A6 thuộc tháng 11, được posted ngày 02/12
acceptance:
  numerical: Đối chiếu sáu khóa và tổng theo từng công ty
  boundaries: Có A2/A4/A6/B2, không có A1/A5
  exclusions: Không có P1, L1 hoặc C1
  authorization: U-A chỉ 140; U-0 không lộ số ngoài quyền
  decision: Chờ thực thi và lưu bằng chứng trên hệ thống thử
```

Đây là **bản đặc tả đầu ra và kỳ vọng**, không phải log một tenant đã chạy. Khi thực hành thật, thay phần `execution` bằng kết quả đo và trạng thái thực tế, ghi người xác nhận cùng vị trí bằng chứng đã được phép chia sẻ. Không điền PASS chỉ vì fixture tính đúng trên giấy.

## 6. Biến, variant và nhiều trang báo cáo

### 6.1. Variant giúp lặp lại lựa chọn, không thay hợp đồng

Sau khi nạp variant, kiểm tra công ty, ledger, khoảng và các điều kiện bổ sung trước khi chạy. Nếu lần này sửa ngày nhưng chưa lưu variant, lần mở sau có thể quay về giá trị cũ tùy cơ chế app. Đặt tên variant dễ nhận diện và ghi rõ chứa khoảng cố định hay biểu thức tương đối; chỉ lưu/chia sẻ khi nằm trong quyền nhiệm vụ.

Không xem việc “bỏ field khỏi filter bar” là xóa giá trị. Khi kết quả thiếu công ty 2000 dù người dùng có quyền, cần kiểm tra một default/variant/context còn giữ 1000, không vội yêu cầu mở quyền.

### 6.2. Một bộ biến chung không bảo đảm mọi trang dùng cùng phạm vi

Trong *review booklet*, SAP phân biệt biến booklet và biến page; biến có thể chỉ tồn tại trong một phần các query. Cần xem mapping của biến tới từng query thay vì tin một field ở đầu booklet chắc chắn giới hạn mọi biểu đồ. [SAP: Variables](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/6b356c79dea443c4bbeeaf0865e04207/2ac420189b444870b53b609ec2f712d7.html)

Ứng dụng nguyên tắc đó vào kiểm thử: nếu trang A là doanh thu theo Posting Date còn trang B là snapshot công nợ tại Key Date, không ép cả hai dùng một khoảng tên “Date” rồi so tổng. Tài liệu hóa biến nào áp dụng cho provider nào, ngày nào là kỳ phát sinh và ngày nào là trạng thái tại mốc. Chỉ đối chiếu khi hai sản phẩm có ngữ nghĩa tương thích.

### 6.3. Khoảng rộng và hiệu năng phải được quản trị có chủ đích

Một ngày hợp lệ không bảo đảm khoảng nhiều năm phù hợp cho báo cáo vận hành. Thử với phạm vi đã được chấp thuận và ngưỡng đáp ứng do dự án xác định. Nếu khoảng cần thiết vượt khả năng hoặc timeout, ghi nhận không hoàn tất; không âm thầm rút xuống 30 ngày rồi đặt tiêu đề cả năm.

Có thể thống nhất chia khoảng thành các lượt riêng khi ngữ nghĩa cho phép, nhưng phải kiểm tra biên không thiếu/trùng, cùng tiền, cùng quyền và dữ liệu có thay đổi giữa các lượt không. Không cộng số dư tại ngày như cộng phát sinh trong kỳ. Việc đổi sang kho lịch sử hoặc luồng trích xuất là quyết định kiến trúc riêng, không là một thao tác chạy report ngầm.

## 7. Lỗi thường gặp và cách sửa

| Cách làm sai/biểu hiện | Hệ quả hoặc nguyên nhân | Cách sửa cụ thể |
|---|---|---|
| Điền đủ biến rồi ghi “báo cáo đúng” | Đầu vào hợp lệ nhưng sai ledger, trạng thái hoặc loại tiền | Đối chiếu contract và mẫu có L1/P1/C1 trước khi nghiệm thu |
| Chọn tháng 11 mà không ghi trường ngày | Posting Date và Document Date cho 210 so 100 trong mẫu | Ghi trường và kiểm thử A2/A4/A5, không chỉ ảnh ô ngày |
| Dùng ngày hiện tại làm mặc định cho mọi yêu cầu | Lần chạy tháng sau đổi phạm vi dù người dùng muốn tái hiện kỳ cũ | Lưu biểu thức lẫn khoảng đã phân giải; dùng fixed interval khi cần theo contract |
| Bỏ điều kiện ngày cuối hoặc dùng sai operator | Dòng âm và dương ở biên đều có thể mất; tổng sai không nhất thiết nhỏ hơn | Thử ngày trước, đúng đầu, đúng cuối và ngày sau khoảng |
| Coi Fiscal Period là tháng trên lịch | Phân bổ sai kỳ ở công ty dùng lịch tài chính khác | Xác minh variant và mapping; lưu năm/kỳ cụ thể |
| Ẩn field hoặc đổi chart rồi nghĩ đã xóa filter | Một default/context vẫn hạn chế kết quả | Xem toàn bộ điều kiện hữu hiệu, reset đúng thao tác app nếu được phép và kiểm tra lại |
| Xuất số đang hiển thị khi lượt mới đang lỗi | Đính kèm kết quả cũ với bộ biến mới | Chỉ xuất sau khi nhận diện lượt thành công; ghi thời điểm và trạng thái làm mới |
| Coi không có dòng là doanh thu bằng 0 | Quyền, nguồn thiếu, sai lọc hoặc lỗi chưa được loại trừ | So với mẫu cùng scope và đọc trạng thái; ghi “chưa xác minh” khi thiếu bằng chứng |
| Thấy R2 khác R1 nên sửa tay ô tổng | Che một chứng từ hạch toán muộn hoặc thay đổi phạm vi | Đối chiếu theo khóa và mốc nguồn; tạo bản điều chỉnh có giải thích |

## 8. Bài thực hành

Các bài độc lập, không cộng dồn lỗi hoặc dùng kết quả của bài trước làm đầu vào ngầm. Khi yêu cầu chưa đủ dữ kiện, chỉ ra chính xác phần thiếu thay vì tự điền thay.

### Bài 1. Đặc tả một lượt chạy trước khi có màn hình

Một quản lý muốn “xem actual tháng 11/2026 của công ty 1000, ledger 0L, VND theo ngày hạch toán”. Report đã xác minh hỗ trợ date interval bao gồm hai biên, Posted-only, đơn vị triệu VND. Công ty 1000 dùng lịch năm dương cho yêu cầu này. Report cho nạp view nhưng chưa biết view hiện tại chứa điều kiện nào; yêu cầu không cần lịch sử tại cutoff cũ.

**Yêu cầu:** Lập bảng tối thiểu tám dòng cho hồ sơ đầu vào/thực thi: report identity, công ty, ledger, trường và khoảng thời gian, Currency/unit, trạng thái, quyền, variant/context và mốc nguồn nếu cần. Chỉ rõ điều đã biết và phần cần kiểm tra; không bịa một kết quả thực thi.

### Bài 2. Kiểm tra biên ngày và trường ngày

Một tập riêng gồm năm dòng Posted, ledger 0L, công ty 1000, triệu VND: X1 có Posting Date 31/10, Document Date 31/10, +10; X2 có hai ngày 01/11, +60; X3 có Posting Date 30/11, Document Date 01/12, −15; X4 có Posting Date 01/12, Document Date 30/11, −20; X5 có hai ngày 15/11, +30. Tất cả đã sẵn sàng trước khi chạy.

**Yêu cầu:** Tính kết quả tháng 11 theo Posting Date và theo Document Date; liệt kê dòng được lấy ở mỗi cách. Với Posting Date, nếu khoảng bị sai thành 02/11–29/11 thì số còn bao nhiêu? Chỉ ra ít nhất hai bằng chứng cần giữ để phân biệt lỗi khoảng với lỗi công thức.

### Bài 3. Tái lập một variant chứa ngày tương đối

Giả định một app đã được kiểm chứng rằng biểu thức “tháng lịch trước” phân giải dựa vào ngày chạy trong ngữ cảnh ngày đã duyệt. Ngày chạy 03/12/2026, biểu thức ra 01/11–30/11. Ngày chạy 03/01/2027, nó ra 01/12–31/12. U-A chỉ được đọc công ty 1000. Một người gửi variant này cho người điều phối có quyền 1000 và 2000, rồi nói “mở lại sẽ ra đúng bộ số U-A từng thấy”. Variant chỉ chứa lựa chọn ngày và không là snapshot dữ liệu.

**Yêu cầu:** Chỉ ra ít nhất ba lý do lời nói trên chưa đủ căn cứ. Viết hồ sơ tối thiểu để tái hiện **phạm vi lựa chọn** tháng 11 và nêu điều kiện bổ sung để tái hiện **bộ số đã công bố**. Không đề xuất mở rộng quyền của U-A.

### Bài 4. Xử lý kết quả cũ và điều chỉnh muộn

Lượt R1 của một báo cáo Posted-only tháng 11 có A=130, B=70, tổng 200; bộ biến là công ty A+B, ledger 0L, VND, Posting Date 01/11–30/11. Ngày 02/12, nguồn posted thêm dòng A+10 với Posting Date 30/11. Ngày 03/12, người dùng đổi bộ lọc chỉ còn A và bấm thực thi nhưng app trả lỗi; vùng kết quả vẫn hiển thị 200 của R1. Ngày 04/12, một lượt thử lại thành công theo scope A, nguồn không đổi sau dòng +10.

**Yêu cầu:** Ghi trạng thái và kết luận được phép ở cả hai lượt 03/12 và 04/12; tính số kỳ vọng ngày 04/12. Nêu ít nhất ba bằng chứng phải giữ, và viết một kết luận điều chỉnh so với R1 không trộn phạm vi A với A+B.

## 9. Câu hỏi tự kiểm tra

1. Một biến bắt buộc đã có default hợp lệ có cần được xác nhận lại về nghĩa nghiệp vụ không? Vì sao?
2. Vì sao chọn đủ ngày đầu/cuối vẫn chưa chứng minh khoảng thời gian đúng yêu cầu?
3. Một Posting Date thuần ngày có nên được dịch −7 giờ vì người chạy ở Việt Nam không? Khi nào mới phải xem múi giờ?
4. Vì sao cùng fixed interval, cùng query và cùng user vẫn có thể ra số khác ở hai ngày chạy?
5. Bỏ chọn một công ty ở filter có phải là bằng chứng người dùng không thể truy cập dữ liệu công ty đó bằng đường khác của ứng dụng không?

## 10. Đáp án gợi ý

<details>
<summary>Đối chiếu bốn bài thực hành</summary>

**Bài 1.** Một bảng hồ sơ đáp ứng có thể là:

| Mục | Nội dung và mức xác nhận |
|---|---|
| Report/app/query | Ghi định danh thật của báo cáo đã kiểm chứng; prompt chưa cho mã nên phải lấy từ hồ sơ/app, không bịa |
| Công ty | Yêu cầu 1000; kiểm tra mã thực tế sau khi nạp view |
| Ledger | Yêu cầu 0L; kiểm tra giá trị hữu hiệu trước chạy |
| Trường thời gian | Posting Date, không thay bằng Document Date |
| Khoảng | 2026-11-01 đến 2026-11-30, bao gồm hai biên; dùng format UI đã parse đúng |
| Currency và đơn vị | VND, triệu VND; không trộn đồng tiền hay đảo đơn vị |
| Trạng thái | Posted-only theo report contract; kiểm tra không có biến/view đổi nghĩa |
| Quyền người chạy | Xác minh tài khoản đại diện được xem 1000; không coi danh mục công ty là bằng chứng quyền |
| Variant/context | Chưa biết điều kiện; phải mở kiểm tra cả filter ẩn/mặc định/điều hướng trước khi xác nhận |
| Thực thi và mốc nguồn | Ghi lúc chạy/làm mới, kết quả mới hay lỗi; đây là actual hiện hành, không tự gọi snapshot lịch sử |

Không ghi PASS hoặc một số tiền vì đề chưa cho dữ liệu thực thi. Xác định đủ phạm vi là chuẩn bị kiểm chứng, chưa là kết quả kiểm chứng.

**Bài 2.** Posting Date lấy X2/X3/X5: `60−15+30=75`. Document Date lấy X2/X4/X5: `60−20+30=70`. Sai khoảng Posting Date 02/11–29/11 chỉ còn X5=30. Bằng chứng gồm bộ biến hữu hiệu với trường ngày/operator/biên và danh sách khóa X2/X3/X4 kèm hai loại ngày. Kết quả đối chiếu theo từng khóa cùng công thức dấu giúp thấy mất/đổi tập dòng trước khi quy lỗi cho phép cộng.

**Bài 3.** Có ít nhất ba khác biệt: ngày chạy làm biểu thức tương đối chọn tháng khác; người điều phối có phạm vi quyền khác; nguồn có thể được cập nhật dù chọn lại cùng tháng. Bảng hồ sơ tối thiểu phải tách điều đã biết khỏi phần cần lấy lại từ bằng chứng gốc:

| Mục tái lập | Giá trị hoặc việc còn phải xác minh |
|---|---|
| Định danh | App/query và phiên bản thực tế của lần gốc; đề chưa cho nên phải lấy lại, không tự đặt mã |
| Ngày tương đối ban đầu | “Tháng lịch trước”, phân giải ngày 03/12/2026 theo ngữ cảnh đã duyệt |
| Trường ngày | Lấy tên trường và vai trò của nó từ lần gốc; đề chưa nói Posting Date hay trường khác nên không tự thay thế |
| Phạm vi cố định cần tái lập | 2026-11-01 đến 2026-11-30 trên đúng trường ngày gốc, bao gồm hai biên nếu đúng operator đã dùng |
| Công ty | 1000, không tự mở sang 2000 vì tài khoản điều phối có quyền rộng hơn |
| Ledger, Currency và đơn vị | Lấy đúng giá trị hữu hiệu từ lần gốc; đề chưa cung cấp nên chưa đủ căn cứ điền |
| Trạng thái và context | Lấy lại điều kiện trạng thái, filter tương tác/ẩn và điều hướng đã áp dụng; chưa được giả định trống |
| Người dùng và quyền | Ghi phạm vi yêu cầu 1000 và kiểm tra bằng tài khoản đã được cấp quyền thích hợp; không mở rộng quyền U-A |
| Thực thi và bằng chứng | Ghi lượt chạy mới, trạng thái làm mới, thời điểm và bản nguồn/kết quả được phép đối chiếu |

Chỉ khi các mục chưa biết đã được bổ sung mới kết luận tái lập được **phạm vi lựa chọn**. Để tái hiện **bộ số đã công bố**, cần thêm bản kết quả hoặc bằng chứng nguồn tại cutoff gốc, quy tắc phiên bản và quyền tiếp cận đã được phép. Variant không phải snapshot; nếu không giữ bằng chứng lịch sử thì phải ghi không đủ khả năng chứng minh bộ số cũ, dù khoảng tháng 11 đã chọn đúng. Không mở rộng quyền U-A.

**Bài 4.** Ngày 03/12 là lượt lỗi theo scope A, chưa có kết quả mới hợp lệ. Số 200 là số R1 của A+B, không được ghi là số A ngày 03/12. Ngày 04/12 thành công, số A kỳ vọng `130+10=140`. Giữ bộ biến từng lượt; lỗi và dấu mốc lượt 03/12; bằng chứng thực thi mới 04/12; khóa dòng A +10 với Posting Date/posted time; đối chiếu A và quyền. Kết luận đúng: “A tháng 11 tăng từ 130 trong phạm vi A của R1 lên 140 ở lần 04/12, do dòng +10 hạch toán vào tháng 11 sau mốc R1. Tổng A+B nếu chạy lại cùng phạm vi và dữ liệu đầy đủ kỳ vọng 210, nhưng lượt 04/12 chỉ chạy A nên chưa là bằng chứng đã đo tổng 210.”

</details>

<details>
<summary>Đối chiếu năm câu hỏi tự kiểm tra</summary>

**Câu 1.** Có. Default có thể đúng kiểu/mã nhưng sai ledger, ngày hoặc mục đích kỳ này; validation kỹ thuật không thay phê duyệt nghiệp vụ.

**Câu 2.** Còn phải xác định trường ngày, kiểu date/timestamp, lịch tài chính, operator, nguồn đủ dữ liệu và những điều kiện giao nhau. Khoảng chữ giống nhau có thể lấy hai tập chứng từ khác nhau.

**Câu 3.** Không dịch một ngày nghiệp vụ thuần ngày. Múi giờ cần kiểm tra với timestamp, phân giải biểu thức tương đối hoặc một chức năng có tham chiếu ngày/giờ được hệ thống quy định; không áp đặt cùng phép chuyển cho mọi trường.

**Câu 4.** Nguồn có thể thêm/sửa/đảo chứng từ thuộc khoảng cũ hoặc trạng thái làm mới khác. Cần giữ cutoff, phiên bản/bằng chứng và đối chiếu theo khóa; fixed interval không là snapshot.

**Câu 5.** Không. Filter lựa chọn không thay quyền nền. Cần thử tài khoản và các đường tiêu thụ được xác định trong phạm vi nghiệm thu, gồm tổng/chi tiết/truy nguồn phù hợp; không suy quyền từ một ảnh chụp đã lọc.

</details>

## 11. Checklist nghiệm thu một lượt chạy

- [ ] Định danh ứng dụng/query, hệ thống, edition/release và câu hỏi nghiệp vụ đã được ghi rõ.
- [ ] Danh mục biến bắt buộc/tùy chọn/mặc định/suy dẫn được lấy từ đúng report, không đoán theo app khác.
- [ ] Công ty, ledger, trạng thái, loại tiền và đơn vị đã được xác nhận theo hợp đồng chỉ tiêu.
- [ ] Trường ngày và vai trò của nó đã rõ; không gọi mọi trường Date là một thứ.
- [ ] Biên khoảng, operator và cách parse giá trị ngày đã được kiểm chứng bằng dòng tại hai đầu và ngoài khoảng.
- [ ] Biểu thức ngày tương đối có giá trị đã phân giải và mốc tham chiếu; fiscal period có lịch phù hợp.
- [ ] Variant/default/context cùng các filter không hiện sẵn đã được rà lại; ẩn field không được coi là xóa điều kiện.
- [ ] Tài khoản đại diện đã được xác minh đúng scope; ca không quyền không lộ tổng hoặc chi tiết ngoài phạm vi.
- [ ] Kết quả được nhận diện là lượt mới thành công, không lấy bảng cũ khi lượt mới lỗi hoặc chưa hoàn tất.
- [ ] Đối chiếu theo công ty, khóa và công thức cùng phạm vi đã khớp; “không có dữ liệu” không bị tự đổi thành số 0.
- [ ] Chênh lệch so lượt cũ có giải thích riêng cho đổi scope, dữ liệu muộn hoặc phiên bản, không sửa tay số để ép khớp.
- [ ] Hồ sơ/bằng chứng được lưu đúng quyền chia sẻ, nêu rõ đã thực thi hay mới là kỳ vọng kiểm thử và người xác nhận.

## 12. Ghi nhớ

Chạy báo cáo là xác lập **một truy vấn có danh tính và phạm vi**, không chỉ là điền vài ô rồi chụp số tổng. Luôn giữ ba bằng chứng đi cùng nhau: điều kiện thực thi, tập chứng từ/số kiểm soát được phép đối chiếu và mốc dữ liệu. Khi một trong ba chưa rõ, kết luận phải dừng ở đúng mức đã xác minh.

## 13. Tài liệu tham khảo

Các nguồn dưới đây là tài liệu chính thức của SAP. Chọn đúng sản phẩm/edition/release trong Help Portal khi áp dụng; bài dùng contract giả định để dạy cách nghiệm thu, không khẳng định các trường và hành vi UI có mặt trên mọi báo cáo.

1. [SAP Help — Using ABAP CDS Analytical Queries: Annotations Explained for BW Experts](https://help.sap.com/docs/SUPPORT_CONTENT/bwplaolap/3361385699.html). Tra khác biệt filter variables/parameters, selection type và các lưu ý theo release; không dùng để suy mọi query đều có cùng input.
2. [SAP Help — G/L Account Flow by Date Function](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0fa84c9d9c634132b7c4abb9ffdd8f06/fcf95f6d1a424028a37593d45f94f625.html). Ví dụ nguồn query thực tế có tính bắt buộc khác nhau giữa company code và fiscal year variant; kiểm tra mục đích cùng giới hạn sử dụng của chính query.
3. [SAP Help — Filter Bar, SAP S/4HANA Cloud Public Edition](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a630d57fc5004c6383e7a81efee7a8bb/bb3d42e09a664be49d88d485a12fa170.html). Tra thao tác filter bar, default và view/variant cho multidimensional data grid apps thuộc phạm vi tài liệu.
4. [SAP Help — Enabling Semantic Operators in the Filter Bar](https://help.sap.com/docs/SAPUI5/538009aec85e4e99b31f4d2de2443abe/fef65d03d01a4b2baca28983a5449cf7.html?locale=en-US&state=PRODUCTION&version=1.108). Tra điều kiện hỗ trợ ngày ngữ nghĩa trong SAPUI5; xác minh cấu hình app thực tế trước khi dùng Today/Last Week.
5. [SAP Help — Fiscal Single Date Functions](https://help.sap.com/docs/SAP_S4HANA_CLOUD/c0c54048d35849128be8e872df5bea6d/89f8ccff992442b6b9793963eafcb503.html). Tra date function dựa trên fiscal year variant và ngày hệ thống; dùng để hiểu ngữ cảnh suy dẫn thay vì đồng nhất kỳ với tháng lịch.
6. [SAP Help — Variables, Analytics](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/6b356c79dea443c4bbeeaf0865e04207/2ac420189b444870b53b609ec2f712d7.html). Tra biến mức booklet/page và mapping tới các query trong review booklet; không coi một bộ lọc chung là bằng chứng mọi provider đều bị giới hạn giống nhau.

7. [SAP Help — Posting Date Range to Fiscal Year per Interval](https://help.sap.com/docs/SAP_S4HANA_CLOUD/c0c54048d35849128be8e872df5bea6d/104f5fe16d7b43fda432ba44d42eb142.html). Tra function chuyển khoảng Posting Date thành khoảng fiscal year period theo fiscal year variant; kiểm tra tính sẵn có và ngữ cảnh sử dụng trước khi áp dụng.
